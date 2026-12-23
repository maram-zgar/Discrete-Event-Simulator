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

### Statistics and state tracking

#### `number_in_system()`

Returns the total number of requests belonging to a given class currently in the system.

It includes:
- Requests waiting in the corresponding queue.
- The request currently being served, if it belongs to that class.

This is important because the queue capacity does not include the request under service.

#### `accumulate()`

Collects time-based statistics between consecutive events.

Since the system state remains unchanged between events, the simulator calculates the elapsed time:

$$
\Delta t = t_{\text{new}} - t_{\text{current}}
$$

It then updates:

- **Busy time:** adds the elapsed time if the server is serving a request.
- **Area under the number-in-system curve:** adds the number of requests multiplied by the elapsed time.

For each class:

$$
A_i = \int_0^t N_i(\tau)\,d\tau
$$

This allows us to calculate the time-average number of requests in the system.

#### `snapshot()`

Returns a readable representation of the current simulation state, including both queue lengths and the server status. It is mainly used for debugging and event tracing.

### Main simulation loop: `run()`

This is the central method of the simulator. It executes the discrete-event simulation over the interval $[0,t]$.

**1. Initialization**

The simulation starts at time zero with:
- Both queues empty.
- The server idle.
- All statistical counters initialized to zero.
- The alternating policy initialized to prefer type 1.

**2. Initial event scheduling**

The first arrival of each request class is generated using its exponential interarrival-time distribution. An additional `END` event is scheduled at the user-defined final time $t$.

**3. Event processing**

The simulator repeatedly extracts the earliest event from the Future Event List.

For each event:
1. Accumulates statistics over the elapsed time.
2. Advances the simulation clock.
3. Processes the event according to its type.
4. Optionally prints a state trace for debugging.

The simulation stops when the `END` event is reached.

**4. Results**

After the simulation ends, `results()` calculates the performance metrics.

### Performance metrics: `results()`

The simulator evaluates the following metrics over $[0,t]$:

| Metric | Formula | Meaning |
|---|---|---|
| Throughput | $\frac{C}{t}$ | Completed requests per minute. |
| Loss rate | $\frac{L}{t}$ | Discarded requests per minute. |
| Loss probability | $\frac{L}{A}$ | Fraction of arrivals that were discarded. |
| Mean response time | $\frac{\sum R_i}{C}$ | Average time from arrival to departure. |
| Server utilization | $\frac{T_{\text{busy}}}{t}$ | Fraction of time the server is busy. |

Where:
- $C$ = number of completed requests.
- $L$ = number of lost requests.
- $A$ = number of arrivals.
- $R_i$ = response time of each completed request.
- $T_{\text{busy}}$ = total time the server was busy.

All metrics are calculated for the entire system and separately for each request class, except server utilization, which is calculated for the whole server.

The `ratio()` helper returns `NaN` when its denominator is zero, since the corresponding metric cannot be defined in that case.

**Important distinction:** Throughput and loss rate are measured per unit of time, whereas loss probability is a proportion of incoming requests.

### Statistical output analysis

A single simulation run can produce results that depend heavily on random variations. To obtain more reliable estimates, the simulator performs multiple independent replications.

Each replication starts with an empty system and uses independent random streams.

#### `t_value()`

Calculates the critical value of the Student's t-distribution for a given confidence level and degrees of freedom.

The function first tries to use `scipy.stats`. If SciPy is not installed, it uses an approximation for the 95% confidence level.

#### `summarize()`

Calculates the mean and confidence interval half-width from the results of independent replications.

First, it removes undefined values (`NaN`), then calculates the sample mean:

$$
\bar{x} = \frac{1}{n}\sum_{i=1}^{n}x_i
$$

The confidence interval half-width is:

$$
H = t_{\alpha/2,n-1}\frac{s}{\sqrt{n}}
$$

Where:
- $n$ = number of valid replications.
- $s$ = sample standard deviation.
- $t_{\alpha/2,n-1}$ = Student's t critical value.
- $H$ = confidence interval half-width.

The final result is presented as:

$$
\boxed{\bar{x} \pm H}
$$

For a 95% confidence level, this represents the estimated mean and its confidence interval.

#### `replicate()`

Runs the simulator multiple times (30 by default).

Each replication:
- Starts from an empty system.
- Uses the same system parameters and selection policy.
- Receives a different replication index to generate independent random streams.
- Calculates its own performance metrics.

The function then combines the results and calculates the mean and confidence interval for every metric.

#### `print_report()`

Displays the simulation results in a readable table.

It reports:
- Throughput.
- Loss rate.
- Loss probability.
- Mean response time.
- Mean number of requests in the system.
- Server utilization.

Results are presented for the whole system and separately for each request class, where applicable.

### Trajectory plotting: `plot_trajectory()`

The `--plot` option draws how the system evolves over $[0,t]$ for **replication 0**. The results table still uses all replications.

During the run, `run()` stores one record in `path` after each event, plus an initial record at time 0 and a final one at $t$. Each record holds:

- The event time.
- The length of each queue.
- The server status (0 = idle, 1 = type 1, 2 = type 2).
- The number of requests of each type in the system.
- Whether a request was dropped at that event.

The figure has three step plots sharing the time axis, since the state only changes at events:

| Panel | Content |
|---|---|
| Queue lengths | Waiting requests per queue, capacities $N_1$ and $N_2$ as dashed lines, dropped requests as red crosses |
| Requests in system | Queued plus in service, per type and in total |
| Server status | Idle, serving type 1, or serving type 2 |

The `last_dropped` flag also adds a `DROPPED (Buffer Full)` tag to the trace printed by `--trace`.

Plotting requires `matplotlib` (`pip install matplotlib`). If it is missing, the program prints a message and skips the plot.

```bash
python simulator.py --policy 2 --time 100 --plot
```

### Command-line interface: `main()`

The `main()` function allows the user to configure and execute the simulation.

The program accepts the following arguments:

| Argument | Purpose | Default |
|---|---|---|
| `--student-id` | Calculates the required policy using student ID modulo 3. | User input |
| `--policy` | Manually selects policy 0, 1 or 2. | Derived from student ID |
| `--time` | Sets the final simulation time in minutes. | User input |
| `--reps` | Number of independent replications. | 30 |
| `--seed` | Base random seed for reproducibility. | 1 |
| `--priority-class` | Selects the priority class for policy 1. | 1 |
| `--trace` | Prints the first K events of a simulation run for debugging. | 0 |
| `--plot` | Plots queues, requests in system and server status for replication 0. | Off |

If the student ID is provided, the policy is determined using:

$$
\boxed{pol = student\_ID \bmod 3}
$$

If no student ID or policy is supplied, the program asks for the student ID at runtime.

Similarly, if the final simulation time is not provided through `--time`, the program requests it from the user.

The program validates that the final time is positive and finite before starting the simulation.

### Running the simulator

The program can be executed in several ways:

**Interactive execution:**

```bash
python simulator.py
```

**Using a student ID and simulation time:**

```bash
python simulator.py --student-id 123456 --time 1000
```

**Manually selecting a policy:**

```bash
python simulator.py --policy 2 --time 1000
```

**Changing the number of replications:**

```bash
python simulator.py --student-id 123456 --time 1000 --reps 100
```

**Displaying the first 15 events for debugging:**

```bash
python simulator.py --policy 2 --time 100 --trace 15
```

The final output provides the estimated performance metrics together with their 95% confidence interval half-widths.