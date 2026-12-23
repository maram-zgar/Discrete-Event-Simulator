import argparse
import heapq
import math
import random
import statistics
from collections import deque
from dataclasses import dataclass

@dataclass(frozen=True) #Unchangeable dataclass
class Params :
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
            self.last_dropped = cls

    def departure(self):
        cls, arrival_time = self.server
        self.completed[cls] += 1
        self.response_sum[cls] += self.clock - arrival_time
        self.server = None
        nxt = self.select_queue()                    # non-preemptive: decide only now
        if nxt is not None:
            self.start_service(nxt, self.queue[nxt].popleft())   # FIFO inside a queue

    # ------------------------------------------------------------ statistics
    def number_in_system(self, cls):
        return len(self.queue[cls]) + (1 if self.server and self.server[0] == cls else 0)

    def accumulate(self, new_time):
        """The state is constant between two events: add (value x duration)."""
        dt = new_time - self.clock
        if self.server is not None:
            self.busy_time += dt
        for c in (1, 2):
            self.area[c] += self.number_in_system(c) * dt

    def snapshot(self):
        server = "idle" if self.server is None else f"type {self.server[0]}"
        return f"q1={len(self.queue[1])} q2={len(self.queue[2]):<2} server={server}"


    # ------------------------------------------------------------ main loop
    def run(self, t_end, trace=0, path=None):
        """Simulate [0, t_end]. trace = events to print; path = list collecting (t, q1, q2)."""
        if t_end <= 0:
            raise ValueError("the final time t must be positive")
        # --- initial state: empty system, idle server
        self.clock = 0.0
        self.queue = {1: deque(), 2: deque()}
        self.server = None
        self.last_dropped = False
        self.last_served = 2          # so that 'alternating' starts by preferring type 1
        # --- statistics
        self.arrivals = {1: 0, 2: 0}
        self.lost = {1: 0, 2: 0}
        self.completed = {1: 0, 2: 0}
        self.response_sum = {1: 0.0, 2: 0.0}
        self.area = {1: 0.0, 2: 0.0}
        self.busy_time = 0.0
        # --- initial Future Event List
        self.fel = []
        self.schedule(self.exponential("arr1", self.p.lam1), ARRIVAL_1)
        self.schedule(self.exponential("arr2", self.p.lam2), ARRIVAL_2)
        self.schedule(t_end, END)

        count = 0
        while True:
            time, event = heapq.heappop(self.fel)    # 1. next event
            self.accumulate(time)                    # 2. statistics of the elapsed interval
            self.clock = time 
            self.last_dropped = False
                                   # 3. advance the clock (next-event)
            if event == END:
                if path is not None:
                    srv = 0 if self.server is None else self.server[0]
                    path.append((time, len(self.queue[1]), len(self.queue[2]), srv,
                                 self.number_in_system(1), self.number_in_system(2), False))
                break
            before = self.snapshot() if count < trace else ""
            if event == DEPARTURE:                   # 4. change state, schedule events
                self.departure()
            else:
                self.arrival(1 if event == ARRIVAL_1 else 2)
            if count < trace:
                drop_tag = "  <-- DROPPED (Buffer Full)" if self.last_dropped else ""
                print(f"t={time:8.3f}  {EVENT_NAMES[event]:<15} [{before}] -> [{self.snapshot()}]{drop_tag}")
                count += 1
            if path is not None:
                srv = 0 if self.server is None else self.server[0]
                path.append((time, len(self.queue[1]), len(self.queue[2]), srv, 
                            self.number_in_system(1), self.number_in_system(2), self.last_dropped))
        return self.results(t_end)

    def results(self, t):
        """Performance metrics of this replication over [0, t]."""
        def ratio(a, b):
            return a / b if b else float("nan")     # undefined, not zero

        out = {}
        for suffix, classes in (("", (1, 2)), ("_1", (1,)), ("_2", (2,))):
            done = sum(self.completed[c] for c in classes)
            lost = sum(self.lost[c] for c in classes)
            arrived = sum(self.arrivals[c] for c in classes)
            out["throughput" + suffix] = done / t
            out["loss_rate" + suffix] = lost / t
            out["loss_probability" + suffix] = ratio(lost, arrived)
            out["response_time" + suffix] = ratio(sum(self.response_sum[c] for c in classes), done)
            out["mean_in_system" + suffix] = sum(self.area[c] for c in classes) / t
        out["utilization"] = self.busy_time / t
        return out


# ---------------------------------------------------------------- plotting
def plot_trajectory(path, params, policy, t_end):
    """Plot queue lengths, requests in system, and server state using step plots."""
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("\n[!] matplotlib is not installed. Run 'pip install matplotlib' to generate plots.")
        return

    times = [p[0] for p in path]
    q1 = [p[1] for p in path]
    q2 = [p[2] for p in path]
    srv = [p[3] for p in path]
    sys1 = [p[4] for p in path]
    sys2 = [p[5] for p in path]
    drops = [(p[0], p[1], p[2]) for p in path if p[6]]

    fig, axes = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
    fig.suptitle(f"Simulation Trajectory — Policy {policy} ({POLICY_NAMES[policy]}) [0, {t_end} min]", fontsize=13)

    # 1. Queue lengths (waiting requests) + capacities + drop markers
    axes[0].step(times, q1, where="post", label="Queue 1 (Type 1)", color="#1f77b4", linewidth=1.5)
    axes[0].step(times, q2, where="post", label="Queue 2 (Type 2)", color="#ff7f0e", linewidth=1.5)
    axes[0].axhline(params.N1, color="#1f77b4", linestyle="--", alpha=0.5, label=f"N1 Capacity ({params.N1})")
    axes[0].axhline(params.N2, color="#ff7f0e", linestyle="--", alpha=0.5, label=f"N2 Capacity ({params.N2})")
    drops = [p for p in path if p[6]]
    if drops:
        drop_t = [p[0] for p in drops]
        drop_y = [params.N1 if p[6] == 1 else params.N2 for p in drops]
        axes[0].scatter(drop_t, drop_y, color="red", marker="x", zorder=5, label="Dropped Request")
    axes[0].set_ylabel("Requests in Queue")
    axes[0].legend(loc="upper right", ncol=3, fontsize=8)
    axes[0].grid(True, alpha=0.3)

    # 2. Total requests in system (Queue + Server)
    axes[1].step(times, sys1, where="post", label="Type 1 in System", color="#1f77b4", alpha=0.8)
    axes[1].step(times, sys2, where="post", label="Type 2 in System", color="#ff7f0e", alpha=0.8)
    axes[1].step(times, [a + b for a, b in zip(sys1, sys2)], where="post",
                 label="Total in System", color="#2ca02c", linewidth=1.5)
    axes[1].set_ylabel("Total Requests in System")
    axes[1].legend(loc="upper right", ncol=3, fontsize=8)
    axes[1].grid(True, alpha=0.3)

    # 3. Server state (0 = Idle, 1 = Serving Type 1, 2 = Serving Type 2)
    axes[2].step(times, srv, where="post", color="#9467bd", linewidth=1.5)
    axes[2].set_yticks([0, 1, 2])
    axes[2].set_yticklabels(["Idle (0)", "Type 1 (1)", "Type 2 (2)"])
    axes[2].set_ylabel("Server Status")
    axes[2].set_xlabel("Simulation Time t [minutes]")
    axes[2].grid(True, alpha=0.3)

    plt.tight_layout()
    plt.show()


# ---------------------------------------------------------------- output analysis
def t_value(df, confidence=0.95):
    """Student-t critical value t_{alpha/2, df}."""
    try:
        from scipy.stats import t
        return float(t.ppf(1 - (1 - confidence) / 2, df))
    except ImportError:                      # approximation, only for 95 %
        z = 1.959964
        return z + (z**3 + z) / (4 * df) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * df**2)


def summarize(samples, confidence=0.95):
    """Mean and half-width of the confidence interval over independent replications."""
    data = [x for x in samples if not math.isnan(x)]
    if not data:
        return float("nan"), float("nan")
    mean = statistics.fmean(data)
    if len(data) < 2:
        return mean, float("nan")
    half = t_value(len(data) - 1, confidence) * statistics.stdev(data) / math.sqrt(len(data))
    return mean, half


def replicate(params, policy, t_end, reps=30, seed=1, priority_class=1):
    """Run 'reps' independent replications; return {metric: (mean, half_width)}."""
    if reps < 2:
        raise ValueError("at least 2 replications are needed for a confidence interval")
    runs = [Simulator(params, policy, seed, r, priority_class).run(t_end) for r in range(reps)]
    return {key: summarize([run[key] for run in runs]) for key in runs[0]}


def print_report(res, policy, t_end, reps, priority_class):
    name = POLICY_NAMES[policy] + (f" (type {priority_class} first)" if policy == 1 else "")
    print(f"\nPolicy {policy}: {name}   interval [0, {t_end:g}] min   {reps} replications")
    print("Values are: mean +/- 95% confidence half-width\n")
    print(f"{'metric':<30}{'whole system':>20}{'type 1':>20}{'type 2':>20}")
    rows = [("throughput [req/min]", "throughput"), ("loss rate [req/min]", "loss_rate"),
            ("loss probability", "loss_probability"), ("mean response time [min]", "response_time"),
            ("mean number in system", "mean_in_system")]
    for label, key in rows:
        cells = "".join(f"{res[key + s][0]:>11.4f} +/-{res[key + s][1]:6.4f}" for s in ("", "_1", "_2"))
        print(f"{label:<30}{cells}")
    print(f"{'server utilization':<30}{res['utilization'][0]:>11.4f} +/-{res['utilization'][1]:6.4f}")


def main():
    ap = argparse.ArgumentParser(description="Two-class single-server queue simulator")
    ap.add_argument("--student-id", type=int, help="policy = student ID mod 3")
    ap.add_argument("--policy", type=int, choices=(0, 1, 2), help="force a policy")
    ap.add_argument("--time", type=float, help="final time t in minutes")
    ap.add_argument("--reps", type=int, default=30, help="independent replications (default 30)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--priority-class", type=int, choices=(1, 2), default=1)
    ap.add_argument("--trace", type=int, default=0, help="print the first K events of one run")
    ap.add_argument("--plot", action="store_true", help="plot queues, requests in system, and server state")
    args = ap.parse_args()

    policy = args.policy
    if policy is None:
        sid = args.student_id if args.student_id is not None else int(input("Student ID: "))
        policy = sid % 3
        print(f"pol = {sid} mod 3 = {policy} ({POLICY_NAMES[policy]})")
    t_end = args.time if args.time is not None else float(input("Final time t [minutes]: "))
    if not (0 < t_end < math.inf):
        ap.error("t must be a positive finite number")

    params = Params()
    path = [(0.0, 0, 0, 0, 0, 0, False)] if args.plot else None

    if args.trace or args.plot:
        if args.trace:
            print("\nTrace of replication 0:")
        Simulator(params, policy, args.seed, 0, args.priority_class).run(t_end, trace=args.trace, path=path)

    res = replicate(params, policy, t_end, args.reps, args.seed, args.priority_class)
    print_report(res, policy, t_end, args.reps, args.priority_class)

    if args.plot:
        plot_trajectory(path, params, policy, t_end)


if __name__ == "__main__":
    main()
