# Discrete even simulator

One server handles two request types, each with its own finite queue. Over long runs, priority to type 1 gives the highest throughput but makes type 2 wait far longer. <br>
![image](image.png)

## 1. Design the system state to describe the operating states in the simulator.

- clock: the current time
- queue[1], queue[2]: the arrival times of th ewaiting requests
- server: idle, or the class and arrival time of th request in service
- last_served: needed for alternating
- fel (Future Event List): a priority queue containing upcoming events ordered by scheduled time


## 2. Identify the dependent and independent events which the system is subject to.

**- Independent:** arrival type 1, arrival type 2, end of observation at t. <br>
**- Dependent:** departurer, which exists only after a service starts.


## 3. For all events, identify how the state changes when an event occurs.

| **Event**    | **Change** |
| -------- | ------- |
| Arrival  | Schedule the next arrival. Then serve if idle, wait if there's room, otherwise lose. |
| Departure | Count it, free the server, and let the policy pick the next request  |
| End    | Stop and calculate the metrics  |


## 4. Start the implementation with Python

**The @dataclass(frozen=True) decorator :** A decorator is a function that modifies the class written under it. **frozen=True** makes the object read-only. This guarantees that all replications use the same parameters.

<br>

### The parameters

| **Field**	 | **Expression** |	**Value**	| **Used in** |
| ------- | ------- | ------- | ------- |
| N1, N2 |	5, 11 |	places |	arrival, to decide whether a request is lost |
| lam1 |	1 / 1.0 |	1.0 req/min |	scheduling the next type 1 arrival |
| lam2 |	1 / 2.0 |	0.5 req/min |	scheduling the next type 2 arrival |
| mu1 |	1 / 0.5 |	2.0 req/min |	type 1 service duration |
| mu2 |	1 / 1.5 |	0.667 req/min |	type 2 service duration |

### POLICY_NAMES
This dictionary maps the number pol to a readable name. **__init__** rejects a number that is not a key. The decision itself is made in **select_queue**.

### __init__

Python calls it when a Simulator is created, and self is that new object. It stores the configuration; the changing state is reset later in run.

| Argument |	Meaning |
| ------- | ------ |
|params |	A Params object, saved as self.p, so the code reads self.p.N1 |
| policy |	0, 1 or 2; anything else raises ValueError |
| seed |	Base seed, which makes runs repeatable |
| replication |	Index of the independent run, which changes the random numbers |
| priority_class |	Type favoured by policy 1; ignored otherwise |

### Exponential

It draws an exponential time by inverse transform. The cumulative distribution is:

$$
F(x) = 1 - e^{-\mathrm{rate}\cdot x}
$$

Setting $F(x) = U$, with $U$ uniform on $[0,1)$, and solving for $x$ gives:

$$
\boxed{X = -\frac{\ln(1-U)}{\mathrm{rate}}}
$$

Using `1.0 - U` keeps the argument in $(0,1]$, so the logarithm of zero never occurs.

For example, with `rate = 2` and `U = 0.5`:

$$
X = -\frac{\ln(1-0.5)}{2} \approx 0.347 \text{ min}
$$

The function produces both interarrival times (rate $\lambda$) and service times (rate $\mu$). Exponential interarrival times are what make the arrivals a Poisson process.

### Event scheduling and service management

The simulator uses a **Future Event List (FEL)** to keep track of upcoming events. It is implemented using Python's `heapq`, which maintains events in chronological order. Each event is stored as a tuple containing its scheduled time and event type.

#### `schedule()`

Adds a new event to the Future Event List. The earliest event is always processed first.

#### `start_service()`

Starts serving a request when the server is available. It:
- Stores the request class and its original arrival time.
- Updates `last_served`, which is needed for the alternating policy.
- Generates an exponential service duration using the corresponding service rate ($\mu_1$ or $\mu_2$).
- Schedules a departure event.

#### `select_queue()`

Implements the three request-selection policies:

| Policy | Selection rule |
|---|---|
| 0 – Random | Randomly selects one of the two non-empty queues. |
| 1 – Priority | Always favours the configured priority class. |
| 2 – Alternating | Alternates between the two request classes. If the preferred queue is empty, it selects the other one. |

If only one queue contains requests, it is selected regardless of the policy. If both are empty, the server remains idle.

### Event handling

#### `arrival()`

Handles incoming requests independently for each class:
1. Schedules the next arrival using the corresponding arrival rate ($\lambda_1$ or $\lambda_2$).
2. Increments the arrival counter.
3. If the server is idle, the request immediately enters service.
4. Otherwise, if its queue has available capacity, the request joins the queue.
5. If the queue is full, the request is discarded and the loss counter is incremented.

The arrival time is stored so that the response time can later be calculated.

#### `departure()`

Handles the completion of a service:
1. Increments the completed-request counter for the corresponding class.
2. Calculates and accumulates its response time (time spent waiting + time in service).
3. Frees the server.
4. Applies the selected queue policy to choose the next request.
5. If a request is waiting, it immediately starts service.

**Important:** Services are non-preemptive. Once a request starts being served, it continues until completion, regardless of which requests arrive afterward.