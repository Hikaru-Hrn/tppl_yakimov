
import socket
import datetime
import struct
from threading import Thread
import queue

#host, port = "95.163.237.76", 5123
host, port = "84.237.21.36", 5123
# sock = socket.create_connection((host, port))
# sock.sendall(b"isu_pt")
# print(sock.recv(1024))   # b"granted"
# sock.sendall(b"get")
# packet = sock.recv(15)   # метка времени, данные, контрольная сумма

# data = struct.unpack(">Qfh", packet[:-1])
# checksum = packet[-1]
# assert sum(packet[:-1]) % 256 == checksum, "Check sum is invalid"
#
# dt, tmp, press = data
# dt = datetime.datetime.fromtimestamp(dt / 1e6)
# print(data, checksum)
# print(dt, tmp, press)

class Request:
    def __init__(self, host, port, q) -> None:
        self.sock = socket.create_connection((host, port))
        self.q = q

    def __call__(self):
        self.sock.sendall(b"isu_pt")
        print(self.sock.recv(1024))   # b"granted"
        self.sock.sendall(b"get")
        packet = self.sock.recv(15)   # метка времени, данные, контрольная сумма
        data = struct.unpack(">Qfh", packet[:-1])
        checksum = packet[-1]
        assert sum(packet[:-1]) % 256 == checksum, "Check sum is invalid"

        dt, tmp, press = data
        dt = datetime.datetime.fromtimestamp(dt / 1e6)
        print(data, checksum)
        print(dt, tmp, press)
        self.q.put((dt, tmp, press))

q = queue.Queue()
t = Thread(target=Request(host, port, q))
t2 = Thread(target=Request(host, port, q))

t.start()
t2.start()
t.join()
t2.join()
print("Done")