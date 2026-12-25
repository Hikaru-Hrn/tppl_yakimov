import time
from threading import Thread, Event
import queue
import argparse

from data_check import clean_temp_pressure, clean_accel
from worker import Request
from writer import Writer


hosts = ["95.163.237.76", "84.237.21.36"]
port1 = 5123
port2 = 5124


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сбор данных с датчиков")
    parser.add_argument("--duration", type=float, default=60, help="Продолжительность сбора в секундах")

    args = parser.parse_args()
    if args.duration <= 0:
        parser.error("--duration должен быть положительным")

    q1 = queue.Queue()
    q2 = queue.Queue()
    stop_event = Event()
    writer_stop_event = Event()

    workers1 = [Request(hosts, port1, q1, stop_event) for _ in range(4)]
    workers2 = [Request(hosts, port2, q2, stop_event, packet_size=21, fmt=">Qiii") for _ in range(4)]
    threads1 = [Thread(target=w) for w in workers1]
    threads2 = [Thread(target=w) for w in workers2]

    writer1 = Writer(q1, "temp_pressure.csv", ["timestamp_us", "temperature", "pressure"], writer_stop_event)
    writer2 = Writer(q2, "accel.csv", ["timestamp_us", "x", "y", "z"], writer_stop_event)
    writers1 = Thread(target=writer1)
    writers2 = Thread(target=writer2)

    writers1.start()
    writers2.start()

    for t in threads1:
        t.start()
    for t in threads2:
        t.start()

    try:
        time.sleep(args.duration)
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        for t in threads1:
            t.join()

        for t in threads2:
            t.join()

        writer_stop_event.set()
        writers1.join()
        writers2.join()

    total_received1 = sum(w.received for w in workers1)
    total_valid1 = sum(w.valid for w in workers1)
    total_received2 = sum(w.received for w in workers2)
    total_valid2 = sum(w.valid for w in workers2)


    saved1 = clean_temp_pressure()
    saved2 = clean_accel()
    print(f"server1: received={total_received1}, valid={total_valid1}, saved={saved1}")
    print(f"server2: received={total_received2}, valid={total_valid2}, saved={saved2}")