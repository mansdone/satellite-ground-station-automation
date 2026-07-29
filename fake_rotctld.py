"""
fake_rotctld.py
===============

A minimal stand-in for Hamlib's `rotctld`, so you can test the tracker
WITHOUT any hardware or Hamlib installation.

It implements just enough of the rotctld TCP protocol for Gpredict-style
position streaming:

    P <az> <el>   set position   -> replies "RPRT 0"
    p             get position   -> replies "<az>\\n<el>\\n"
    S             stop           -> replies "RPRT 0"
    q / Q         close the client connection

The virtual rotator slews toward the commanded position at a fixed rate,
so you can watch azimuth / elevation move over time, just like a real
antenna rotator.

Usage
-----
Terminal 1:
    python fake_rotctld.py

Terminal 2:
    python track.py track "ISS ZARYA"

Later, to use the REAL Hamlib dummy rotator instead, just stop this and
run:  rotctld -m 1 -T 127.0.0.1 -t 4533   (the tracker needs no changes).
"""

import socket
import threading
import time

from config import ROTCTLD_HOST, ROTCTLD_PORT

SLEW_RATE = 6.0   # degrees per second (typical az/el rotator speed)


class VirtualRotator:
    """A virtual rotator that slews toward its commanded target."""

    def __init__(self):
        self.cur_az = 0.0
        self.cur_el = 0.0
        self.tgt_az = 0.0
        self.tgt_el = 0.0
        self.lock = threading.Lock()

    def set_target(self, az, el):
        with self.lock:
            self.tgt_az = az % 360.0
            self.tgt_el = max(0.0, min(90.0, el))

    def position(self):
        with self.lock:
            return self.cur_az, self.cur_el

    def run(self):
        last = time.time()
        while True:
            now = time.time()
            dt = now - last
            last = now
            step = SLEW_RATE * dt
            with self.lock:
                self.cur_az = self._slew_az(self.cur_az, self.tgt_az, step)
                self.cur_el = self._slew_el(self.cur_el, self.tgt_el, step)
            time.sleep(0.05)

    @staticmethod
    def _slew_az(cur, tgt, step):
        delta = tgt - cur
        if delta > 180:            # take the shortest way around
            delta -= 360
        elif delta < -180:
            delta += 360
        if abs(delta) <= step:
            return tgt % 360.0
        return (cur + step * (1 if delta > 0 else -1)) % 360.0

    @staticmethod
    def _slew_el(cur, tgt, step):
        delta = tgt - cur
        if abs(delta) <= step:
            return tgt
        return cur + step * (1 if delta > 0 else -1)


def handle_client(conn, addr, rotor):
    print(f"[fake-rotctld] client connected: {addr}")
    try:
        _serve(conn, rotor)
    except OSError as e:
        # client vanished -> just drop this connection, keep the server up
        print(f"[fake-rotctld] connection error from {addr}: {e}")
    finally:
        try:
            conn.close()
        except OSError:
            pass
    print(f"[fake-rotctld] client disconnected: {addr}")


def _serve(conn, rotor):
    with conn:
        f = conn.makefile("rw", encoding="utf-8", newline="\n")
        for line in f:
            parts = line.strip().split()
            if not parts:
                continue
            op = parts[0]

            if op == "P" and len(parts) >= 3:
                try:
                    rotor.set_target(float(parts[1]), float(parts[2]))
                    f.write("RPRT 0\n")
                except ValueError:
                    f.write("RPRT -8\n")
            elif op == "p":
                az, el = rotor.position()
                f.write(f"{az:.6f}\n{el:.6f}\n")
            elif op == "S":
                az, el = rotor.position()
                rotor.set_target(az, el)      # stop => hold current position
                f.write("RPRT 0\n")
            elif op in ("q", "Q"):
                break
            else:
                f.write("RPRT -1\n")
            f.flush()


def main():
    rotor = VirtualRotator()
    threading.Thread(target=rotor.run, daemon=True).start()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((ROTCTLD_HOST, ROTCTLD_PORT))
    srv.listen(1)

    print(f"[fake-rotctld] listening on {ROTCTLD_HOST}:{ROTCTLD_PORT}  (Ctrl+C to stop)")
    print("[fake-rotctld] emulating a Hamlib dummy rotator")

    try:
        while True:
            conn, addr = srv.accept()
            threading.Thread(
                target=handle_client, args=(conn, addr, rotor), daemon=True
            ).start()
    except KeyboardInterrupt:
        print("\n[fake-rotctld] shutting down.")
    finally:
        srv.close()


if __name__ == "__main__":
    main()
