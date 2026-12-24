import csv
import queue

class Writer:
    def __init__(self, q, filename, headers, stop_event) -> None:
        self.q = q
        self.filename = filename
        self.headers = headers
        self.stop_event = stop_event
        self.saved = 0

    def __call__(self):
        with open(self.filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.headers)
            seen = set()
            while not self.stop_event.is_set() or not self.q.empty():
                try:
                    t = self.q.get(timeout=0.5)
                    if t not in seen:
                        seen.add(t)
                        writer.writerow(t)
                        self.saved += 1
                        if self.saved % 50 == 0: f.flush()
                except queue.Empty:
                    continue
