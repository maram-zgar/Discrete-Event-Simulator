from dataclasses import dataclass
import random
import math
import heapq

@dataclass(frozen=False) #Unchangeable dataclass
class params :
    # Define the parameters for the model
    N1: int = 5  # Number of places in Queue 1
    N2: int = 11 # Number of places in Queue 2
    lam1: float = 1 / 1.0  # Arrival rates [req/min]
    lam2: float = 1 / 2.0
    mu1: float = 1 / 0.5  # Service rates [req/min]
    mu2: float = 1 / 1.5

POLICY_NAMES = { 0: "Random", 1: "Priority", 2: "Alternating"}

# Event types
ARRIVAL_1, ARRIVAL_2, DEPARTURE, END = 1, 2, 3, 4
EVENT_NAMES = {1: "ARRIVAL type 1", 2: "ARRIVAL type 2", 3: "DEPARTURE", 4: "END"}

class Simulator:
    def __init__(self, params, policy, seed=1, replication=0, priority_class=1):
        if policy not in POLICY_NAMES:
            raise ValueError("policy must be 0, 1 or 2")
        self.p = params
        self.policy = policy
        self.priority_class = priority_class
        self.rng = {name: random.Random(f"{seed}/{replication}/{name}") for name in ("arr1", "arr2", "srv1", "srv2", "choice")}

    def exponential(self, stream, rate):
        # 
        return -math.log(1.0 - self.rng[stream].random()) / rate

    # ------------------------------------------------------------ helpers
    def schedule(self, time, event):
        """Insert an event in the Future Event List (a binary heap ordered by time)."""
        heapq.heappush(self.fel, (time, event))

    def start_service(self, cls, arrival_time):
        self.server = (cls, arrival_time)
        self.last_served = cls
        duration = self.exponential(f"srv{cls}", self.p.mu1 if cls == 1 else self.p.mu2)
        self.schedule(self.clock + duration, DEPARTURE)

    def select_queue(self):
        """THE POLICY. Returns the class to serve next, or None if both queues are empty."""
        waiting = [c for c in (1, 2) if self.queue[c]]
        if not waiting:
            return None
        if len(waiting) == 1:            # only one choice: same for all policies
            return waiting[0]
        if self.policy == 0:             # random among the non-empty queues
            return 1 if self.rng["choice"].random() < 0.5 else 2
        if self.policy == 1:             # fixed (non-preemptive) priority
            return self.priority_class
        return 2 if self.last_served == 1 else 1     # alternate

    # ------------------------------------------------------------ event routines
    def arrival(self, cls):
        lam, capacity = (self.p.lam1, self.p.N1) if cls == 1 else (self.p.lam2, self.p.N2)
        # independent event: it schedules its own successor
        self.schedule(self.clock + self.exponential(f"arr{cls}", lam),
                      ARRIVAL_1 if cls == 1 else ARRIVAL_2)
        self.arrivals[cls] += 1
        if self.server is None:                      # idle server: serve immediately
            self.start_service(cls, self.clock)
        elif len(self.queue[cls]) < capacity:        # wait in the proper queue
            self.queue[cls].append(self.clock)       # remember the arrival time
        else:                                        # buffer full: request discarded
            self.lost[cls] += 1

    def departure(self):
        cls, arrival_time = self.server
        self.completed[cls] += 1
        self.response_sum[cls] += self.clock - arrival_time
        self.server = None
        nxt = self.select_queue()                    # non-preemptive: decide only now
        if nxt is not None:
            self.start_service(nxt, self.queue[nxt].popleft())   # FIFO inside a queue