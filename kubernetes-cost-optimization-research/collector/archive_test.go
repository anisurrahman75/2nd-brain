package main

import (
	"bytes"
	"compress/gzip"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func mustArchive(t *testing.T, dir string) *archive {
	t.Helper()
	a, err := openArchive(dir)
	if err != nil {
		t.Fatal(err)
	}
	return a
}

func mustAppend(t *testing.T, a *archive, s snapshot) {
	t.Helper()
	if err := a.append(s); err != nil {
		t.Fatal(err)
	}
}

type transportFunc func(*http.Request) (*http.Response, error)

func (f transportFunc) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }

func TestCollectArchive(t *testing.T) {
	mux := http.NewServeMux()
	mux.HandleFunc("/api/v1/nodes", func(w http.ResponseWriter, _ *http.Request) {
		io.WriteString(w, `{"items":[{"metadata":{"name":"n"},"status":{"addresses":[{"type":"InternalIP","address":"127.0.0.1"}]}}]}`)
	})
	mux.HandleFunc("/api/v1/pods", func(w http.ResponseWriter, _ *http.Request) {
		io.WriteString(w, `{"items":[
            {"metadata":{"name":"one","uid":"p1","namespace":"svc","ownerReferences":[
                {"kind":"ReplicaSet","name":"web","uid":"rs1","controller":true}]},
             "spec":{"nodeName":"n","resources":{"limits":{"cpu":"2"}},"overhead":{"cpu":"5m"},
                "initContainers":[{"name":"sidecar","restartPolicy":"Always","resources":{"requests":{"cpu":"3m"}}}],
                "containers":[{"name":"web","resources":{
                "requests":{"cpu":"10m","memory":"32Mi"},"limits":{"cpu":"1","memory":"128Mi"}}}]},
             "status":{"phase":"Running"}},
            {"metadata":{"name":"two","uid":"p2","namespace":"svc","ownerReferences":[
                {"kind":"ReplicaSet","name":"web","uid":"rs1","controller":true}]},
             "spec":{"nodeName":"n","hostNetwork":true},"status":{"phase":"Running"}},
            {"metadata":{"name":"other","uid":"p3","namespace":"else"},"status":{"phase":"Pending"}}
        ]}`)
	})
	mux.HandleFunc("/stats/summary", func(w http.ResponseWriter, _ *http.Request) {
		io.WriteString(w, `{"node":{"nodeName":"n"},"pods":[
            {"podRef":{"uid":"p1"},
             "cpu":{"time":"2026-11-24T15:00:03Z","usageNanoCores":0},
             "memory":{"time":"2026-11-24T15:00:04Z","workingSetBytes":23},
             "network":{"time":"2026-11-24T15:00:05Z","rxBytes":123,"txBytes":45}},
            {"podRef":{"uid":"p2"},"network":{"rxBytes":100,"txBytes":200}}
        ]}`)
	})
	client := &http.Client{Transport: transportFunc(func(r *http.Request) (*http.Response, error) {
		w := httptest.NewRecorder()
		mux.ServeHTTP(w, r)
		return w.Result(), nil
	})}
	dir := t.TempDir()
	token := filepath.Join(dir, "token")
	if err := os.WriteFile(token, []byte("fixture"), 0600); err != nil {
		t.Fatal(err)
	}
	c := collector{client, client, "https://fixture", token}
	s, err := c.collect(t.Context())
	if err != nil {
		t.Fatal(err)
	}
	a := mustArchive(t, dir)
	defer a.close()
	mustAppend(t, a, s)
	path := a.file.Name()
	if err := readArchive(path, false); err != nil {
		t.Fatal(err)
	}
	f, err := os.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	var out bytes.Buffer
	end, _, err := scanMembers(f, a.day, &out)
	if err != nil {
		t.Fatal(err)
	}
	var r rawRecord
	if err := json.Unmarshal(out.Bytes(), &r); err != nil {
		t.Fatal(err)
	}
	p := r.Pods[0]
	resources := p.Spec.Containers[0].Resources
	if r.Schema != 1 || r.Version == "" || !r.Time.Equal(s.Time) || p.Metadata.Owners[0].UID != "rs1" ||
		p.CPU == nil || *p.CPU.Cores != 0 || *p.Memory.WorkingSet != 23 || *p.Network.RxBytes != 123 || *p.Network.TxBytes != 45 ||
		p.CPU.Time.Second() != 3 || p.Memory.Time.Second() != 4 || p.Network.Time.Second() != 5 ||
		p.Spec.Resources.Limits["cpu"] != "2" || p.Spec.Overhead["cpu"] != "5m" ||
		p.Spec.InitContainers[0].RestartPolicy != "Always" || p.Spec.InitContainers[0].Resources.Requests["cpu"] != "3m" ||
		resources.Requests["cpu"] != "10m" || resources.Limits["memory"] != "128Mi" || p.RunningReplicas != 2 ||
		r.Pods[1].RunningReplicas != 2 || r.Pods[1].Network != nil || r.Pods[2].RunningReplicas != 0 || r.Pods[2].CPU != nil {
		t.Fatalf("unexpected record: %s", out.Bytes())
	}
	t.Logf("three-pod fixture: %d compressed bytes per scrape", end)
}

func TestResumeAndRotate(t *testing.T) {
	dir := t.TempDir()
	a := mustArchive(t, dir)
	s := snapshot{time.Date(2026, 11, 24, 23, 58, 0, 0, time.UTC), []node{}, []pod{}}
	mustAppend(t, a, s)
	if second, err := openArchive(dir); err == nil {
		second.close()
		t.Fatal("allowed two writers")
	}
	if err := a.append(s); err == nil {
		t.Fatal("allowed duplicate scrape")
	}
	path := a.file.Name()
	s.Time = s.Time.Add(time.Minute)
	prior, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	mustAppend(t, a, s)
	a.close()
	stat, err := os.Stat(path)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.Truncate(path, stat.Size()-3); err != nil {
		t.Fatal(err)
	}
	if err := readArchive(path, false); !errors.Is(err, io.ErrUnexpectedEOF) {
		t.Fatalf("torn gzip trailer: %v", err)
	}
	a = mustArchive(t, dir)
	defer a.close()
	got, err := os.ReadFile(path)
	if err != nil || !bytes.Equal(prior, got) {
		t.Fatal("committed prefix changed", err)
	}
	mustAppend(t, a, s)
	s.Time = s.Time.Add(time.Minute)
	mustAppend(t, a, s)
	if path == a.file.Name() {
		t.Fatal("did not rotate at UTC midnight")
	}
	for _, p := range []string{path, a.file.Name()} {
		if err := readArchive(p, false); err != nil {
			t.Fatal(err)
		}
	}
}

func TestRejectDamagedArchive(t *testing.T) {
	const day = "2026-11-24"
	const valid = `{"schemaVersion":1,"collectorVersion":"1","time":"2026-11-24T01:00:00Z","nodes":[],"pods":[]}` + "\n"
	for name, line := range map[string]string{
		"unknown-schema": strings.Replace(valid, `"schemaVersion":1`, `"schemaVersion":2`, 1),
		"wrong-day":      strings.Replace(valid, day, "2026-11-25", 1),
		"bad-json":       "{\n",
		"checksum":       valid,
	} {
		t.Run(name, func(t *testing.T) {
			var b bytes.Buffer
			gz := gzip.NewWriter(&b)
			if _, err := io.WriteString(gz, line); err != nil {
				t.Fatal(err)
			}
			if err := gz.Close(); err != nil {
				t.Fatal(err)
			}
			if name == "checksum" {
				b.Bytes()[b.Len()-8] ^= 1
			}
			dir := t.TempDir()
			path := filepath.Join(dir, day+archiveSuffix)
			if err := os.WriteFile(path, b.Bytes(), 0600); err != nil {
				t.Fatal(err)
			}
			if err := readArchive(path, false); err == nil {
				t.Fatal("reader accepted damage")
			}
			if a, err := openArchive(dir); err == nil {
				a.close()
				t.Fatal("writer accepted damage")
			}
			got, err := os.ReadFile(path)
			if err != nil || !bytes.Equal(got, b.Bytes()) {
				t.Fatal("damaged archive modified", err)
			}
		})
	}
}

func TestArchiveOutlivesRollingStore(t *testing.T) {
	dir := t.TempDir()
	raw := filepath.Join(dir, "raw")
	a := mustArchive(t, raw)
	s := snapshot{time.Date(2026, 10, 1, 0, 0, 0, 0, time.UTC), []node{}, []pod{}}
	mustAppend(t, a, s)
	dayOne := a.file.Name()
	if err := persist(dir, s, 35*24*time.Hour); err != nil {
		t.Fatal(err)
	}
	a.close()
	a = mustArchive(t, raw)
	defer a.close()
	if err := a.append(s); err == nil {
		t.Fatal("restart allowed a duplicate timestamp")
	}
	s.Time = s.Time.AddDate(0, 0, 36)
	mustAppend(t, a, s)
	if err := persist(dir, s, 35*24*time.Hour); err != nil {
		t.Fatal(err)
	}
	rolling, err := filepath.Glob(filepath.Join(dir, "*.json"))
	if err != nil || len(rolling) != 1 {
		t.Fatalf("expected one rolling snapshot, got %v, %v", rolling, err)
	}
	ts, ok := snapshotTime(filepath.Base(rolling[0]))
	if !ok || !ts.Equal(s.Time) {
		t.Fatalf("unexpected surviving snapshot %s", rolling[0])
	}
	if err := readArchive(dayOne, false); err != nil {
		t.Fatal(err)
	}
}
