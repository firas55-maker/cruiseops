# Mathematical model

## Model A: speed, consumption and schedule (CP-SAT)

### Sets
- $L=\{1,\dots,6\}$: legs, in order.
- $S_l=\{10.0, 10.1,\dots, \bar v_l\}$: allowed speeds (kn), $\bar v_l=\min(v_{max}, cap_l)$ from query Q7.
- $C=\{fuel, ets, duration, comfort, safety\}$: criteria.

### Parameters
$D_l$ distance (nm); $P_l, A_l$ published departure and arrival (min); $\tau$ tolerance (min); $m$ minimum port stay (420 min); $H_l$ mean and $H^{90}_l$ 90th-percentile wave height; $G_l$ max gust; $k, a, b$ fuel constants; $w_c\ge0$ with $\sum_c w_c=1$.

Pre-computed for $s\in S_l$:
$$t_{l,s}=\lceil 60 D_l/s\rceil,\quad F_{l,s}=k s^3 \frac{t_{l,s}}{60}(1+aH_l^{\,b}),\quad E_{l,s}=3.114\,F_{l,s}$$
$$z^{fuel}=p_f F,\quad z^{ets}=p_{CO_2}\,\phi\,E\,r_{USD},\quad z^{duration}=t,\quad z^{comfort}=100-Q,\quad z^{safety}=R$$
$$Q_{l,s}=100\,e^{-0.5\max(0,H^{90}_l-1.5)\sqrt{t_{l,s}/720}}\,e^{-\max(0,s-18)/3}\,e^{-\max(0,H^{90}_l-2.5)\max(0,s-15)/5}$$
$$R_{l,s}=50\left[\mathrm{clip}\!\left(\tfrac{H^{max}_l-1.5}{2.5},0,1.5\right)+\mathrm{clip}\!\left(\tfrac{G_l-20}{15},0,1.5\right)\right]\left(\tfrac{s}{v_{max}}\right)^2$$

### Variables
$x_{l,s}\in\{0,1\}$; $v_l=\sum_s s\,x_{l,s}$ (speed); $t_l=\sum_s t_{l,s}x_{l,s}$ (sailing time); $d_l, a_l$ integer departure and arrival (min).

### Constraints
$$\sum_{s\in S_l}x_{l,s}=1\quad\forall l$$
$$a_l=d_l+t_l,\qquad a_l\le A_l+\tau$$
$$P_l-\tau\le d_l\le P_l+\tau$$
$$d_{l+1}\ge a_l+m\qquad l=1..5$$

### Objective (weighted sum)
$$\min\sum_{c\in C}w_c\,\frac{\sum_{l,s}(z^c_{l,s}-\min_s z^c_{l,s})\,x_{l,s}}{\sum_l(\max_s z^c_{l,s}-\min_s z^c_{l,s})}$$
plus negligible tie-breakers (fuel, deviation from published departure).

### Epsilon-constraint (Pareto)
$$\min\sum_{l,s}(z^{fuel}+z^{ets})x_{l,s}\quad\text{s.t.}\quad\sum_{l,s}z^{c}_{l,s}x_{l,s}\le\varepsilon$$
for $c\in\{comfort, duration\}$ and 15 values of $\varepsilon$ between the best value of $c$ and its value at minimum cost. Dominated points are removed.

### Reference S1
Published times, $v_l=D_l/(A_l-P_l)$, no optimisation.

## Model B: weather routing (Dijkstra)
Graph $G=(N,E)$ of waypoints around the reference route, edges crossing land removed. Edge cost $w_e=\ell_e\,(1+0.35\,\bar H_e^2/2.5)$. Shortest path from departure to arrival port.

## Model C: compliance
For every (leg, regulation) pair linked in the graph (query Q8): margin = limit − observed value (speed, $H^{90}$, or distance to quiet hours). Negative margin is a violation, or advice for voluntary measures.
