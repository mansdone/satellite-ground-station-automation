import socket

from config import ROTCTLD_HOST, ROTCTLD_PORT


class RotatorError(Exception):
    """Raised when the rotctld daemon rejects a command."""
    pass


class RotatorController:
    """
    Minimal Hamlib rotctld client.

    Speaks the SAME TCP protocol Gpredict uses when you press "Engage":
    it sends "P <az> <el>" to move the rotator and "p" to read the
    current position.

    Works, unchanged, against:
        * the bundled Python simulator   ->  python fake_rotctld.py
        * Hamlib's real dummy rotator     ->  rotctld -m 1
        * any real Hamlib-supported rotator controller
    """

    def __init__(self, host=ROTCTLD_HOST, port=ROTCTLD_PORT):
        self.host = host
        self.port = port
        self.sock = None
        self.io = None

    # ------------------------------------------------------------------
    # Connection
    # ------------------------------------------------------------------
    def connect(self):
        self.close()                      # never leak a previous socket
        self.sock = socket.create_connection((self.host, self.port), timeout=5)
        self.io = self.sock.makefile("rw", encoding="utf-8", newline="\n")
        print(f"🔌 Connected to rotctld at {self.host}:{self.port}")

    def reconnect(self):
        """Re-establish a dropped link (daemon restarted, cable glitch…)."""
        self.connect()

    def close(self):
        # Close the text wrapper first, swallowing the flush error that a
        # already-dead socket raises. Otherwise Python finalizes it later
        # during GC and prints a noisy "Exception ignored" traceback.
        if self.io:
            try:
                self.io.close()
            except OSError:
                pass
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None
        self.io = None

    def _send(self, command):
        if not self.io:
            raise RotatorError("Not connected. Call connect() first.")
        try:
            self.io.write(command + "\n")
            self.io.flush()
        except OSError as e:
            # link dropped mid-command -> surface as RotatorError so the
            # caller can recover instead of dying with a socket traceback
            self.close()
            raise RotatorError(f"connection lost while sending {command!r}: {e}")

    def _readline(self):
        if not self.io:
            raise RotatorError("Not connected.")
        try:
            line = self.io.readline()
        except OSError as e:
            self.close()
            raise RotatorError(f"connection lost while reading: {e}")
        if line == "":                    # peer closed the connection
            self.close()
            raise RotatorError("connection closed by rotctld")
        return line.strip()

    # ------------------------------------------------------------------
    # Commands
    # ------------------------------------------------------------------
    def set_position(self, az, el):
        """Point the rotator at azimuth / elevation (degrees)."""
        az = az % 360.0
        self._send(f"P {az:.2f} {el:.2f}")
        reply = self._readline()
        if not reply.startswith("RPRT 0"):
            raise RotatorError(f"set_position failed: {reply!r}")

    def get_position(self):
        """Read current (az, el) from the rotator, in degrees."""
        self._send("p")
        az_line = self._readline()
        if az_line.startswith("RPRT"):
            raise RotatorError(f"get_position failed: {az_line!r}")
        el_line = self._readline()
        return float(az_line), float(el_line)

    def park(self, az=0.0, el=0.0):
        """Move the rotator to its idle / park position."""
        self.set_position(az, el)

    def stop(self):
        """Halt any current rotator motion (Hamlib 'S')."""
        self._send("S")
        self._readline()
