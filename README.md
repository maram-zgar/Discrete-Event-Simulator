# Discrete Event Simulation – Exercise 1

**Course:** Dependable Computing: Modeling and Simulation  
**Academic Year:** 2026/2027

## Project Description

This project implements a **Discrete Event Simulation (DES)** of a single-server system handling two different classes of requests. The objective is to model the system's behavior over a user-defined simulation period and evaluate its performance under a specified request selection policy.

The system receives two types of requests according to independent Poisson arrival processes. Each request class has its own queue with a limited buffer capacity and its own service rate. Requests arriving when their corresponding queue is full are discarded. The server processes requests one at a time, following a non-preemptive service discipline.

## System Configuration

The simulation uses the following parameters:

| Parameter | Value | Description |
|---|---:|---|
| N1 | 5 | Maximum capacity of queue 1 |
| N2 | 11 | Maximum capacity of queue 2 |
| λ1 | 1 request/min | Arrival rate of class 1 |
| λ2 | 0.5 requests/min | Arrival rate of class 2 |
| μ1 | 2 requests/min | Service rate of class 1 |
| μ2 | 2/3 requests/min | Service rate of class 2 |

## Request Selection Policies

The server's request selection policy is determined by the student's university ID:

**pol = student ID mod 3**

Three policies are possible:

- **Policy 0 – Random Selection:** The server randomly selects one of the non-empty queues.
- **Policy 1 – Priority Selection:** The server gives priority to one request class, selected by the student.
- **Policy 2 – Alternating Selection:** The server alternates between the two queues, switching to the other queue whenever the selected one is empty.

## Performance Metrics

The simulation evaluates the following performance metrics over a user-defined time interval [0, t]:

1. **System Throughput:** The number or rate of successfully completed requests.
2. **System Loss Rate:** The rate of requests discarded because their corresponding queues are full.
3. **Mean Response Time:** The average time between a request's arrival and its completion.
4. **Server Utilization:** The proportion of simulation time during which the server is busy.

## Objective

The main objective is to analyze the performance of the system under the selected scheduling policy, understand how requests are handled under limited buffer capacities, and evaluate the impact of the scheduling strategy on throughput, request losses, response time, and server utilization.

The simulation duration is provided by the user at runtime.
