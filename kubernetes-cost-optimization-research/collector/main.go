package main

import (
	"context"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"
)

const serviceAccount = "/var/run/secrets/kubernetes.io/serviceaccount"

type objectMeta struct {
	UID       string  `json:"uid"`
	Name      string  `json:"name"`
	Namespace string  `json:"namespace,omitempty"`
	Owners    []owner `json:"ownerReferences,omitempty"`
	Zone      string  `json:"zone,omitempty"`
}

type owner struct {
	UID        string `json:"uid,omitempty"`
	Kind       string `json:"kind"`
	Name       string `json:"name"`
	Controller bool   `json:"controller"`
}

type network struct {
	Time    time.Time `json:"time"`
	RxBytes *uint64   `json:"rxBytes,omitempty"`
	TxBytes *uint64   `json:"txBytes,omitempty"`
}

type usage struct {
	CPU *struct {
		Time  time.Time `json:"time"`
		Cores *uint64   `json:"usageNanoCores,omitempty"`
	} `json:"cpu,omitempty"`
	Memory *struct {
		Time       time.Time `json:"time"`
		WorkingSet *uint64   `json:"workingSetBytes,omitempty"`
	} `json:"memory,omitempty"`
	Network *network `json:"network,omitempty"`
}

type namedUsage struct {
	Name string `json:"name"`
	usage
}

type summary struct {
	Node struct {
		Name string `json:"nodeName"`
		usage
	} `json:"node"`
	Pods []struct {
		Ref struct {
			UID string `json:"uid"`
		} `json:"podRef"`
		Containers []namedUsage `json:"containers"`
		usage
	} `json:"pods"`
}

type resources struct {
	Requests map[string]string `json:"requests,omitempty"`
	Limits   map[string]string `json:"limits,omitempty"`
}

type containerSpec struct {
	Name          string    `json:"name"`
	Resources     resources `json:"resources"`
	RestartPolicy string    `json:"restartPolicy,omitempty"`
}

type pod struct {
	RunningReplicas int        `json:"runningReplicas"`
	Metadata        objectMeta `json:"metadata"`
	Spec            struct {
		NodeName       string            `json:"nodeName"`
		HostNetwork    bool              `json:"hostNetwork"`
		Containers     []containerSpec   `json:"containers"`
		InitContainers []containerSpec   `json:"initContainers,omitempty"`
		Resources      *resources        `json:"resources,omitempty"`
		Overhead       map[string]string `json:"overhead,omitempty"`
	} `json:"spec"`
	Status struct {
		Phase string `json:"phase"`
	} `json:"status"`
	Containers []namedUsage `json:"containers,omitempty"`
	usage
}

type node struct {
	Metadata    objectMeta        `json:"metadata"`
	Allocatable map[string]string `json:"allocatable,omitempty"`
	Observed    bool              `json:"observed"`
	usage
}

type snapshot struct {
	Time  time.Time `json:"time"`
	Nodes []node    `json:"nodes"`
	Pods  []pod     `json:"pods"`
}

type collector struct {
	api, kubelet *http.Client
	endpoint     string
	tokenPath    string
}

func client(caPath string, insecure bool) (*http.Client, error) {
	ca, err := os.ReadFile(caPath)
	if err != nil {
		return nil, err
	}
	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM(ca) {
		return nil, fmt.Errorf("invalid CA in %s", caPath)
	}
	return &http.Client{
		Timeout:       15 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
		Transport: &http.Transport{TLSClientConfig: &tls.Config{
			RootCAs: pool, MinVersion: tls.VersionTLS12, InsecureSkipVerify: insecure,
		}},
	}, nil
}

func get(ctx context.Context, c *http.Client, url, token string, result any) error {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return err
	}
	req.Header.Set("Authorization", "Bearer "+token)
	resp, err := c.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("GET %s returned %s", url, resp.Status)
	}
	return json.NewDecoder(io.LimitReader(resp.Body, 64<<20)).Decode(result)
}

func (c collector) collect(ctx context.Context) (snapshot, error) {
	var result snapshot
	token, err := os.ReadFile(c.tokenPath)
	if err != nil {
		return result, err
	}
	bearer := strings.TrimSpace(string(token))
	var pods struct{ Items []pod }
	var nodes struct {
		Items []struct {
			Metadata struct {
				objectMeta
				Labels map[string]string `json:"labels"`
			} `json:"metadata"`
			Status struct {
				Allocatable map[string]string                `json:"allocatable"`
				Addresses   []struct{ Type, Address string } `json:"addresses"`
			} `json:"status"`
		}
	}
	if err := get(ctx, c.api, c.endpoint+"/api/v1/nodes", bearer, &nodes); err != nil {
		return result, err
	}
	if err := get(ctx, c.api, c.endpoint+"/api/v1/pods", bearer, &pods); err != nil {
		return result, err
	}
	result = snapshot{Time: time.Now().UTC(), Nodes: []node{}, Pods: pods.Items}
	podIndex := make(map[string]*pod, len(result.Pods))
	for i := range result.Pods {
		p := &result.Pods[i]
		podIndex[p.Metadata.UID] = p
	}
	for _, n := range nodes.Items {
		record := node{Metadata: n.Metadata.objectMeta, Allocatable: n.Status.Allocatable}
		record.Metadata.Zone = n.Metadata.Labels["topology.kubernetes.io/zone"]
		var addr string
		for _, address := range n.Status.Addresses {
			if address.Type == "InternalIP" && net.ParseIP(address.Address) != nil {
				addr = address.Address
				break
			}
		}
		var stats summary
		if addr != "" {
			err := get(ctx, c.kubelet, "https://"+net.JoinHostPort(addr, "10250")+"/stats/summary", bearer, &stats)
			switch {
			case err != nil:
				log.Printf("kubelet %s: %v", record.Metadata.Name, err)
			case stats.Node.Name != record.Metadata.Name:
				log.Printf("kubelet summary node mismatch for %s", record.Metadata.Name)
			default:
				record.Observed = true
				record.usage = stats.Node.usage
				for _, entry := range stats.Pods {
					p := podIndex[entry.Ref.UID]
					if p == nil || p.Spec.NodeName != record.Metadata.Name {
						continue
					}
					p.usage = entry.usage
					if p.Spec.HostNetwork {
						p.Network = nil
					}
					p.Containers = entry.Containers
				}
			}
		}
		result.Nodes = append(result.Nodes, record)
	}
	setReplicaCounts(result.Pods)
	return result, nil
}

func files(dir string) ([]os.DirEntry, error) {
	items, err := os.ReadDir(dir)
	if errors.Is(err, os.ErrNotExist) {
		return nil, nil
	}
	return items, err
}

func snapshotTime(name string) (time.Time, bool) {
	if !strings.HasSuffix(name, ".json") {
		return time.Time{}, false
	}
	ns, err := strconv.ParseInt(strings.TrimSuffix(name, ".json"), 10, 64)
	return time.Unix(0, ns), err == nil
}

func persist(dir string, value snapshot, retention time.Duration) error {
	f, err := os.CreateTemp(dir, ".sample-*")
	if err != nil {
		return err
	}
	defer os.Remove(f.Name())
	writeErr := json.NewEncoder(f).Encode(value)
	if err := errors.Join(writeErr, f.Close()); err != nil {
		return err
	}
	name := strconv.FormatInt(value.Time.UnixNano(), 10) + ".json"
	if err := os.Rename(f.Name(), filepath.Join(dir, name)); err != nil {
		return err
	}
	items, err := files(dir)
	if err != nil {
		return err
	}
	for _, item := range items {
		if ts, ok := snapshotTime(item.Name()); ok && ts.Before(value.Time.Add(-retention)) {
			if err := os.Remove(filepath.Join(dir, item.Name())); err != nil {
				log.Printf("retention: %v", err)
			}
		}
	}
	return nil
}

func export(dir string, since time.Time) error {
	items, err := files(dir)
	if err != nil {
		return err
	}
	for _, item := range items {
		if ts, ok := snapshotTime(item.Name()); !ok || ts.Before(since) {
			continue
		}
		f, err := os.Open(filepath.Join(dir, item.Name()))
		if errors.Is(err, os.ErrNotExist) {
			continue // The collector may have expired the snapshot after listing.
		}
		if err != nil {
			return err
		}
		_, err = io.Copy(os.Stdout, f)
		if err := errors.Join(err, f.Close()); err != nil {
			return err
		}
	}
	return nil
}

func run() error {
	dir := flag.String("data", "/data", "snapshot directory")
	interval := flag.Duration("interval", time.Minute, "collection interval")
	retention := flag.Duration("retention", 35*24*time.Hour, "snapshot retention")
	kubeletCA := flag.String("kubelet-ca", serviceAccount+"/ca.crt", "CA that signs kubelet serving certificates")
	lab := flag.Bool("lab-kubelet-insecure", false, "allow self-signed kubelet certificates in an isolated lab")
	exportWindow := flag.Duration("export", 0, "write snapshots in this look-back period to stdout and exit")
	rawDir := flag.String("raw-dir", "", "daily archive directory (default DATA/raw)")
	rawCheck := flag.Bool("raw-check", false, "validate daily archive files given as arguments")
	rawRead := flag.Bool("raw-read", false, "validate and print archived snapshots as NDJSON")
	flag.Parse()
	if *rawCheck || *rawRead {
		if *rawCheck && *rawRead || flag.NArg() == 0 {
			return errors.New("choose one raw reader mode and supply daily archive files")
		}
		for _, path := range flag.Args() {
			if err := readArchive(path, *rawRead); err != nil {
				return fmt.Errorf("%s: %w", path, err)
			}
		}
		return nil
	}
	if *exportWindow > 0 {
		return export(*dir, time.Now().Add(-*exportWindow))
	}
	if *interval <= 0 || *retention <= 0 || *exportWindow < 0 {
		return errors.New("interval and retention must be positive and export must be nonnegative")
	}
	if err := os.MkdirAll(*dir, 0700); err != nil {
		return err
	}
	api, err := client(serviceAccount+"/ca.crt", false)
	if err != nil {
		return err
	}
	kubelet, err := client(*kubeletCA, *lab)
	if err != nil {
		return err
	}
	host, port := os.Getenv("KUBERNETES_SERVICE_HOST"), os.Getenv("KUBERNETES_SERVICE_PORT")
	if host == "" || port == "" {
		return errors.New("collector requires in-cluster API configuration")
	}
	c := collector{api: api, kubelet: kubelet, endpoint: "https://" + net.JoinHostPort(host, port), tokenPath: serviceAccount + "/token"}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if *rawDir == "" {
		*rawDir = filepath.Join(*dir, "raw")
	}
	archive, err := openArchive(*rawDir)
	if err != nil {
		return err
	}
	defer archive.close()
	ticks := time.Tick(*interval)
	for {
		value, err := c.collect(ctx)
		if err == nil {
			if err := archive.append(value); err != nil {
				return fmt.Errorf("raw archive: %w", err)
			}
			err = persist(*dir, value, *retention)
		}
		if err != nil && ctx.Err() == nil {
			log.Printf("sample failed: %v", err)
		}
		select {
		case <-ctx.Done():
			return nil
		case <-ticks:
		}
	}
}

func main() {
	if err := run(); err != nil {
		log.Fatal(err)
	}
}
