from dataclasses import dataclass
import random
import math

@dataclass(frozen=False) #Unchangeable dataclass
class params :
    # Define the parameters for the model
    N1: int = 5  # Number of places in Queue 1
    N1: int = 11 # Number of places in Queue 2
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