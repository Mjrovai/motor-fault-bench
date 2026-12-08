# MLP evaluation

Split: unknown-condition split, held-out: torque_circulation_20Nm_2000rpm, torque_circulation_40Nm_2000rpm, speed_circulation_20Nm_2000rpm, speed_circulation_40Nm_2000rpm

Architecture: 54 -> 128 -> 64 -> 24, ReLU, dropout 0.2

Overall accuracy: 46.58%  (8049/17280 windows)

| Class | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| health | 0.121 | 0.017 | 0.029 | 720 |
| bend | 0.158 | 0.496 | 0.240 | 720 |
| static_eccentricity_L | 0.490 | 0.065 | 0.115 | 720 |
| static_eccentricity_H | 0.701 | 0.676 | 0.688 | 720 |
| dynamic_eccentricity | 0.288 | 0.435 | 0.346 | 720 |
| broken_bar | 0.528 | 0.039 | 0.072 | 720 |
| winding_L | 0.409 | 0.192 | 0.261 | 720 |
| winding_H | 0.341 | 0.360 | 0.350 | 720 |
| voltage_unbalance_L | 1.000 | 1.000 | 1.000 | 720 |
| bearing_inner_L | 0.712 | 0.175 | 0.281 | 720 |
| bearing_inner_H | 0.414 | 0.136 | 0.205 | 720 |
| bearing_outer_L | 0.897 | 0.144 | 0.249 | 720 |
| bearing_outer_H | 0.310 | 0.265 | 0.286 | 720 |
| bearing_ball_L | 0.856 | 0.497 | 0.629 | 720 |
| bearing_ball_H | 0.765 | 0.921 | 0.836 | 720 |
| bearing_outer_H_and_inner_H | 0.978 | 0.983 | 0.981 | 720 |
| broken_bar_and_bearing_inner_H | 0.648 | 0.097 | 0.169 | 720 |
| broken_bar_and_bearing_outer_H | 0.478 | 0.107 | 0.175 | 720 |
| dynamic_eccentricity_and_bearing_inner_H | 0.224 | 0.982 | 0.365 | 720 |
| dynamic_eccentricity_and_bearing_outer_H | 0.301 | 0.939 | 0.456 | 720 |
| static_eccentricity_H_and_bearing_inner_H | 0.914 | 0.854 | 0.883 | 720 |
| static_eccentricity_H_and_bearing_outer_H | 0.975 | 0.756 | 0.851 | 720 |
| winding_H_and_bearing_inner_H | 0.690 | 0.510 | 0.586 | 720 |
| winding_H_and_bearing_outer_H | 0.650 | 0.533 | 0.586 | 720 |

Most frequent confusions (true -> predicted, count):
- bearing_inner_H -> dynamic_eccentricity_and_bearing_inner_H: 570
- broken_bar_and_bearing_inner_H -> dynamic_eccentricity_and_bearing_inner_H: 561
- bearing_inner_L -> dynamic_eccentricity_and_bearing_inner_H: 464
- broken_bar -> bend: 455
- bearing_outer_H -> dynamic_eccentricity_and_bearing_outer_H: 430
- health -> bend: 392
- bearing_outer_L -> dynamic_eccentricity_and_bearing_outer_H: 378
- broken_bar_and_bearing_outer_H -> dynamic_eccentricity_and_bearing_outer_H: 325
- winding_H_and_bearing_inner_H -> dynamic_eccentricity_and_bearing_inner_H: 324
- winding_L -> winding_H: 295

| Condition | Test accuracy | Windows |
|---|---|---|
| torque_circulation_20Nm_2000rpm | 43.5% | 4320 |
| torque_circulation_40Nm_2000rpm | 45.9% | 4320 |
| speed_circulation_20Nm_2000rpm | 47.0% | 4320 |
| speed_circulation_40Nm_2000rpm | 50.0% | 4320 |
