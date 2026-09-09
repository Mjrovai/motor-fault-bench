# MLP evaluation

Split: unknown-condition split, held-out: torque_circulation_20Nm_2000rpm, torque_circulation_40Nm_2000rpm, speed_circulation_20Nm_2000rpm, speed_circulation_40Nm_2000rpm

Architecture: 54 -> 128 -> 64 -> 22, ReLU, dropout 0.2

Overall accuracy: 96.86%  (15343/15840 windows)

| Class | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| healthy | 0.918 | 0.951 | 0.935 | 720 |
| unbalance | 0.997 | 0.994 | 0.996 | 720 |
| bent_shaft | 1.000 | 1.000 | 1.000 | 720 |
| static_ecc_L | 0.978 | 0.883 | 0.928 | 720 |
| static_ecc_H | 0.888 | 0.981 | 0.932 | 720 |
| dynamic_ecc | 1.000 | 0.999 | 0.999 | 720 |
| broken_bar | 0.987 | 0.949 | 0.967 | 720 |
| winding_L | 0.922 | 0.919 | 0.921 | 720 |
| winding_H | 0.913 | 0.924 | 0.919 | 720 |
| volt_unbal_L | 1.000 | 1.000 | 1.000 | 720 |
| volt_unbal_H | 1.000 | 1.000 | 1.000 | 720 |
| bearing_inner_L | 0.991 | 0.938 | 0.964 | 720 |
| bearing_inner_H | 0.932 | 0.976 | 0.954 | 720 |
| bearing_outer_L | 0.945 | 0.887 | 0.915 | 720 |
| bearing_outer_H | 0.910 | 0.989 | 0.948 | 720 |
| bearing_ball | 0.969 | 0.983 | 0.976 | 720 |
| bearing_compound | 0.993 | 0.983 | 0.988 | 720 |
| outer_H+static_ecc | 0.997 | 0.990 | 0.994 | 720 |
| outer_H+unbalance | 0.994 | 0.999 | 0.997 | 720 |
| outer_H+broken_bar | 1.000 | 0.978 | 0.989 | 720 |
| winding_H+outer_H | 0.994 | 0.993 | 0.994 | 720 |
| winding_H+inner_H | 0.999 | 0.993 | 0.996 | 720 |

Most frequent confusions (true -> predicted, count):
- static_ecc_L -> static_ecc_H: 82
- winding_L -> winding_H: 58
- winding_H -> winding_L: 55
- bearing_outer_L -> bearing_outer_H: 54
- broken_bar -> healthy: 37
- bearing_inner_L -> bearing_inner_H: 33
- healthy -> bearing_outer_L: 29
- bearing_outer_L -> healthy: 22
- bearing_inner_H -> bearing_ball: 15
- static_ecc_H -> static_ecc_L: 14

| Condition | Test accuracy | Windows |
|---|---|---|
| torque_circulation_20Nm_2000rpm | 97.0% | 3960 |
| torque_circulation_40Nm_2000rpm | 97.9% | 3960 |
| speed_circulation_20Nm_2000rpm | 97.3% | 3960 |
| speed_circulation_40Nm_2000rpm | 95.4% | 3960 |
