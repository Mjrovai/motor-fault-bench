# MLP evaluation

Split: run-level split (runs 0..R-3 train, R-2 val, R-1 test)

Architecture: 54 -> 128 -> 64 -> 22, ReLU, dropout 0.2

Overall accuracy: 96.95%  (11475/11836 windows)

| Class | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| healthy | 0.891 | 0.989 | 0.937 | 538 |
| unbalance | 0.989 | 0.998 | 0.994 | 538 |
| bent_shaft | 1.000 | 1.000 | 1.000 | 538 |
| static_ecc_L | 0.946 | 0.918 | 0.932 | 538 |
| static_ecc_H | 0.914 | 0.944 | 0.929 | 538 |
| dynamic_ecc | 1.000 | 1.000 | 1.000 | 538 |
| broken_bar | 0.985 | 0.996 | 0.991 | 538 |
| winding_L | 0.994 | 0.933 | 0.963 | 538 |
| winding_H | 0.937 | 0.996 | 0.966 | 538 |
| volt_unbal_L | 1.000 | 1.000 | 1.000 | 538 |
| volt_unbal_H | 1.000 | 1.000 | 1.000 | 538 |
| bearing_inner_L | 0.980 | 0.890 | 0.933 | 538 |
| bearing_inner_H | 0.914 | 0.983 | 0.947 | 538 |
| bearing_outer_L | 0.913 | 0.857 | 0.884 | 538 |
| bearing_outer_H | 0.929 | 0.931 | 0.930 | 538 |
| bearing_ball | 0.990 | 0.957 | 0.974 | 538 |
| bearing_compound | 0.983 | 0.985 | 0.984 | 538 |
| outer_H+static_ecc | 0.996 | 0.993 | 0.994 | 538 |
| outer_H+unbalance | 0.998 | 0.989 | 0.993 | 538 |
| outer_H+broken_bar | 0.994 | 0.980 | 0.987 | 538 |
| winding_H+outer_H | 0.994 | 0.994 | 0.994 | 538 |
| winding_H+inner_H | 0.996 | 0.994 | 0.995 | 538 |

Most frequent confusions (true -> predicted, count):
- bearing_outer_L -> healthy: 53
- static_ecc_L -> static_ecc_H: 44
- winding_L -> winding_H: 36
- bearing_outer_H -> bearing_outer_L: 34
- bearing_inner_L -> bearing_inner_H: 32
- static_ecc_H -> static_ecc_L: 28
- bearing_outer_L -> bearing_outer_H: 19
- bearing_ball -> bearing_inner_H: 12
- bearing_inner_L -> healthy: 12
- bearing_inner_L -> bearing_outer_L: 8

| Condition | Test accuracy | Windows |
|---|---|---|
| torque_circulation_20Nm_1000rpm | 95.3% | 990 |
| torque_circulation_20Nm_2000rpm | 98.7% | 990 |
| torque_circulation_20Nm_3000rpm | 100.0% | 990 |
| torque_circulation_40Nm_1000rpm | 94.9% | 990 |
| torque_circulation_40Nm_2000rpm | 98.8% | 990 |
| torque_circulation_40Nm_3000rpm | 99.9% | 990 |
| speed_circulation_20Nm_1000rpm | 94.9% | 968 |
| speed_circulation_20Nm_2000rpm | 95.7% | 990 |
| speed_circulation_20Nm_3000rpm | 96.4% | 990 |
| speed_circulation_40Nm_1000rpm | 95.5% | 968 |
| speed_circulation_40Nm_2000rpm | 94.5% | 990 |
| speed_circulation_40Nm_3000rpm | 98.8% | 990 |
