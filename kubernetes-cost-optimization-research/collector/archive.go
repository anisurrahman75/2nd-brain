package main

import (
	"bufio"
	"bytes"
	"compress/gzip"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"time"
)

const (
	archiveSuffix    = ".ndjson.gz"
	schemaVersion    = 1
	collectorVersion = "1.0.0"
)

type workloadKey struct{ namespace, kind, name, uid string }

func workload(p *pod) workloadKey {
	for _, o := range p.Metadata.Owners {
		if o.Controller {
			return workloadKey{p.Metadata.Namespace, o.Kind, o.Name, o.UID}
		}
	}
	return workloadKey{p.Metadata.Namespace, "Pod", p.Metadata.Name, p.Metadata.UID}
}

func runningCounts(pods []pod) map[workloadKey]int {
	counts := make(map[workloadKey]int)
	for i := range pods {
		if pods[i].Status.Phase == "Running" {
			counts[workload(&pods[i])]++
		}
	}
	return counts
}

func setReplicaCounts(pods []pod) {
	counts := runningCounts(pods)
	for i := range pods {
		pods[i].RunningReplicas = counts[workload(&pods[i])]
	}
}

type rawRecord struct {
	Schema  int    `json:"schemaVersion"`
	Version string `json:"collectorVersion"`
	snapshot
}

type archive struct {
	dir        *os.File // Directory lock covers recovery, rotation and appends.
	file       *os.File
	day        string
	last       time.Time
	compressor *gzip.Writer
}

func (a *archive) close() {
	if a.file != nil {
		a.file.Close()
	}
	a.dir.Close()
}

func openArchive(path string) (*archive, error) {
	if err := os.MkdirAll(path, 0700); err != nil {
		return nil, err
	}
	dir, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	a := &archive{dir: dir}
	if err := syscall.Flock(int(dir.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		dir.Close()
		return nil, fmt.Errorf("lock %s: %w", path, err)
	}
	if err := a.resume(); err != nil {
		a.close()
		return nil, err
	}
	return a, nil
}

func (a *archive) resume() error {
	entries, err := a.dir.ReadDir(-1)
	if err != nil {
		return err
	}
	for _, entry := range entries {
		day, ok := strings.CutSuffix(entry.Name(), archiveSuffix)
		if !ok {
			continue
		}
		if _, err := time.Parse(time.DateOnly, day); err != nil {
			return err
		}
		if day > a.day {
			a.day = day
		}
	}
	if a.day == "" {
		return nil
	}
	a.file, err = os.OpenFile(filepath.Join(a.dir.Name(), a.day+archiveSuffix), os.O_RDWR|os.O_APPEND, 0600)
	if err != nil {
		return err
	}
	end, last, err := scanMembers(a.file, a.day, nil)
	a.last = last
	if errors.Is(err, io.ErrUnexpectedEOF) {
		log.Printf("recovering incomplete raw member in %s at byte %d", a.file.Name(), end)
		if err := a.file.Truncate(end); err != nil {
			return err
		}
		return a.file.Sync()
	}
	return err
}

func (a *archive) append(s snapshot) error {
	if !s.Time.After(a.last) {
		return fmt.Errorf("non-increasing snapshot time %s after %s", s.Time, a.last)
	}
	day := s.Time.UTC().Format(time.DateOnly)
	if day < a.day {
		return fmt.Errorf("archive day precedes %s", a.day)
	}
	if day != a.day {
		if a.file != nil {
			if err := a.file.Close(); err != nil {
				return err
			}
		}
		f, err := os.OpenFile(filepath.Join(a.dir.Name(), day+archiveSuffix), os.O_WRONLY|os.O_CREATE|os.O_EXCL|os.O_APPEND, 0600)
		if err != nil {
			return err
		}
		a.file, a.day = f, day
		if err := a.dir.Sync(); err != nil {
			return err
		}
	}
	if a.compressor == nil {
		a.compressor = gzip.NewWriter(a.file)
	} else {
		a.compressor.Reset(a.file)
	}
	if err := json.NewEncoder(a.compressor).Encode(rawRecord{schemaVersion, collectorVersion, s}); err != nil {
		return err
	}
	if err := a.compressor.Close(); err != nil {
		return err
	}
	if err := a.file.Sync(); err != nil {
		return err
	}
	a.last = s.Time
	return nil
}

// Each scrape is a complete gzip member. Only a physical short read of the
// final member permits truncation. Schema, JSON and checksum errors stop recovery.
func scanMembers(f *os.File, day string, out io.Writer) (end int64, last time.Time, err error) {
	input := bufio.NewReader(f)
	var line bytes.Buffer
	var gz *gzip.Reader
	for {
		if _, err := input.Peek(1); err != nil {
			if errors.Is(err, io.EOF) {
				err = nil
			}
			return end, last, err
		}
		if gz == nil {
			gz, err = gzip.NewReader(input)
		} else {
			err = gz.Reset(input)
		}
		if err != nil {
			return end, last, err
		}
		gz.Multistream(false)
		line.Reset()
		if _, err := line.ReadFrom(gz); err != nil {
			return end, last, err
		}
		if err := gz.Close(); err != nil {
			return end, last, err
		}
		var r rawRecord
		if err := json.Unmarshal(line.Bytes(), &r); err != nil {
			return end, last, err
		}
		if !bytes.HasSuffix(line.Bytes(), []byte{'\n'}) || bytes.Count(line.Bytes(), []byte{'\n'}) != 1 ||
			r.Schema != schemaVersion || r.Version == "" || r.Time.IsZero() || !r.Time.After(last) ||
			r.Time.UTC().Format(time.DateOnly) != day || r.Nodes == nil || r.Pods == nil {
			return end, last, fmt.Errorf("invalid raw record at byte %d", end)
		}
		counts := runningCounts(r.Pods)
		for i := range r.Pods {
			p := &r.Pods[i]
			if p.Metadata.UID == "" || p.Metadata.Namespace == "" || p.Metadata.Name == "" || p.RunningReplicas != counts[workload(p)] {
				return end, last, fmt.Errorf("invalid pod identity or replica count at byte %d", end)
			}
		}
		if out != nil {
			if _, err := out.Write(line.Bytes()); err != nil {
				return end, last, err
			}
		}
		pos, err := f.Seek(0, io.SeekCurrent)
		if err != nil {
			return end, last, err
		}
		end, last = pos-int64(input.Buffered()), r.Time
	}
}

func readArchive(path string, emit bool) error {
	day, ok := strings.CutSuffix(filepath.Base(path), archiveSuffix)
	if !ok {
		return errors.New("expected YYYY-MM-DD.ndjson.gz")
	}
	if _, err := time.Parse(time.DateOnly, day); err != nil {
		return err
	}
	f, err := os.Open(path)
	if err != nil {
		return err
	}
	defer f.Close()
	var out io.Writer
	if emit {
		out = os.Stdout
	}
	end, _, err := scanMembers(f, day, out)
	if err == nil && end == 0 {
		return errors.New("empty archive")
	}
	return err
}
