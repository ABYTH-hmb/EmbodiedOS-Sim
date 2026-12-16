package pilot

import (
	"testing"
	"time"
)

func TestCaptureCadence(t *testing.T) {
	for _, c := range []struct {
		ms, spent int
		paired    bool
		want      int
	}{
		{200, 0, true, 200}, {200, 1100, true, 100}, {200, 1200, true, 25}, {200, 2000, true, 25},
		{200, 0, false, 25}, {10, 0, true, 10}, {10, 3000, true, 10},
	} {
		if got := captureWaitInterval(time.Duration(c.ms)*time.Millisecond, time.Duration(c.spent)*time.Millisecond, c.paired); got != time.Duration(c.want)*time.Millisecond {
			t.Fatal(c, got)
		}
	}
}
