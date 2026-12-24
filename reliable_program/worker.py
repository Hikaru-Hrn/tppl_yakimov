import socket
import struct


class Request:
    def __init__(self, hosts, port, q, stop_event, packet_size:int = 15, fmt:str = ">Qfh") -> None:
        self.hosts = hosts
        self.port = port
        self.q = q
        self.packet_size = packet_size
        self.fmt = fmt # >Qfh или >Qiii

        self.received = 0
        self.valid = 0
        self.stop_event = stop_event

        self.host_idx = 0

    def __call__(self):
        while not self.stop_event.is_set():
            connected = False
            try:
                with socket.create_connection((self.hosts[self.host_idx], self.port), timeout=3) as sock:
                    sock.sendall(b"isu_pt")
                    resp = sock.recv(1024)
                    if resp != b'granted':
                        raise ConnectionError("Connection error")

                    connected = True
                    bad_streak = 0
                    while not self.stop_event.is_set():
                        sock.sendall(b"get")
                        packet = sock.recv(1024)
                        if not packet:
                            raise ConnectionError("No packet received")
                        checksum = packet[-1]
                        self.received += 1
                        if len(packet) == self.packet_size and sum(packet[:-1]) % 256 == checksum:
                            self.valid += 1
                            bad_streak = 0

                            data = struct.unpack(self.fmt, packet[:-1])

                            self.q.put(data)

                        else:
                            bad_streak += 1
                            if bad_streak > 3:
                                break

            except OSError:
                if not connected:
                    self.host_idx = (self.host_idx + 1) % len(self.hosts)
                self.stop_event.wait(0.2)