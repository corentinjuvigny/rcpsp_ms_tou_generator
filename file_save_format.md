# Instance file format

An instance is a plain-text file made of `n + 3` non-empty lines. Tokens on a
line are separated by arbitrary runs of blanks; trailing blanks and a final
empty line are ignored. Let `n` be the number of tasks, `m` the number of
resource types and `T` the length of the planning horizon.

## Grammar

```
<file>       ::= <header> <eol>
                 <capacities> <eol>
                 ( <task-line> <eol> ) x n
                 <cost-line> <eol>

<header>     ::= n  m
<capacities> ::= B_0  B_1  ...  B_{m-1}
<task-line>  ::= p_j  r_{j,0} ... r_{j,m-1}  q_j  s_{j,1} ... s_{j,q_j}
<cost-line>  ::= c_0  c_1  ...  c_{T-1}
```

## Fields

| Symbol      | Type            | Meaning |
|-------------|-----------------|---------|
| `n`         | int `> 0`       | Number of tasks. Tasks are indexed `0 .. n-1` in line order. |
| `m`         | int `> 0`       | Number of resource types, indexed `0 .. m-1`. |
| `B_k`       | int `>= 0`      | Capacity (constant availability) of resource `k`. Resource `0` is the distinguished *machine* resource: `B_0` is the number of machines running in parallel (`1` in the sample). |
| `p_j`       | int `>= 0`      | Processing time (duration) of task `j`. |
| `r_{j,k}`   | int `>= 0`      | Amount of resource `k` used by task `j` while it runs. By convention `r_{j,0}` is `0` or `1`: a task with `r_{j,0} > 0` is an *energy / machine task* (`is_ee_task`), it must be processed on the machine and is subject to on/off/idle state handling; in the datasets such tasks have `r_{j,k} = 0` for `k >= 1`. |
| `q_j`       | int `>= 0`      | Number of immediate successors of task `j` (`0` for a sink). |
| `s_{j,i}`   | int in `[0, n-1]` | Index of the `i`-th successor of `j` (**0-based**, global over the whole file). The precedence arc `j -> s_{j,i}` forbids `s_{j,i}` from starting before `j` finishes. The induced digraph must be acyclic. |
| `c_t`       | real `>= 0`     | Energy unit price during period `t`. The number of values on this line *defines* the horizon `T = maxDuration()`; periods are `0 .. T-1`. The line may be empty (`T = 0`, no cost data). |

The energy cost of a machine task `j` started at period `i` is

```
c_job(j, i) = On.cost * sum_{t = i}^{i + p_j - 1} c_t
```

Machine state-transition costs and durations (on->off, off->on, on->idle,
idle->on) and the per-period on/idle/off costs are fixed constants in the
solver, not part of the file.

## Example: `instances-standard/10_1.txt`

```
320 5
1 34 33 44 42
1 0 0 0 0 0 3 1 2 3
5 0 8 1 10 1 3 4 5 11
...
9 1 0 0 0 0 3 20 21 24
...
1 0 0 0 0 0 0
133.83 133.97 141.84 135.2 144.21 164.92 270.28 ... 303.27
```

- Line 1: `n = 320` tasks, `m = 5` resources.
- Line 2: capacities `(B_0 .. B_4) = (1, 34, 33, 44, 42)`, i.e. one machine plus four renewable resources.
- Line 3: task `0` has `p_0 = 1`, no resource use, and successors `{1, 2, 3}` (a dummy source).
- The line `9 1 0 0 0 0 3 20 21 24` is an energy task (`r_{.,0} = 1`, duration `9`, successors `{20, 21, 24}`).
- The last task line `1 0 0 0 0 0 0` is a dummy sink (`q = 0`).
- The final line lists `T` energy prices.

## Remarks

- Only `n > 0` and `m > 0` are validated on read. Out-of-range successor indices, a cost line shorter or longer than expected, or a non-acyclic precedence graph are not diagnosed by the parser (the precedence graph build later rejects cycles).
- Files such as `instances-standard/10_1.txt` concatenate several independent projects; each project is bracketed by a dummy source (`p = 1`, no resources, successors are the project's first real tasks) and a dummy sink (`p = 1`, no resources, `q = 0`). The leading number in the file name is the number of concatenated projects.