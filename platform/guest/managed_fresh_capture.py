"""Select a real depth publication made after the first sensor reply."""
import time


def next_depth(sensors):
    first, initial=sensors.latest_timed("camera.depth")
    deadline=initial["guest_request_ns"]+1_500_000_000
    requests=1
    while time.monotonic_ns()<deadline:
        time.sleep(.016)
        current, clock=sensors.latest_timed("camera.depth")
        requests+=1
        if current.generation!=first.generation or clock["scene"]!=initial["scene"]:
            raise ValueError("Scene changed while acquiring the next depth image")
        if clock["guest_receive_ns"]>deadline:
            break
        if current.sequence>first.sequence and clock["host_capture_ns"]>initial["host_serve_ns"]:
            # Preserve both raw clocks. Selection does not reset capture time.
            return current, dict(clock, first_sequence=first.sequence, initial_capture_ns=initial["host_capture_ns"],
                                 initial_serve_ns=initial["host_serve_ns"], initial_request_ns=initial["guest_request_ns"],
                                 acquisition_requests=requests)
    raise TimeoutError("No new depth image in the original frame age budget")
