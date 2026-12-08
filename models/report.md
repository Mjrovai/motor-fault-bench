# MLP evaluation

Split: run-level split (runs 0..R-3 train, R-2 val, R-1 test)

Architecture: 54 -> 128 -> 64 -> 24, ReLU, dropout 0.2

Overall accuracy: 70.62%  (9153/12960 windows)

| Class | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| health | 0.522 | 0.394 | 0.449 | 540 |
| bend | 0.472 | 0.515 | 0.492 | 540 |
| static_eccentricity_L | 0.384 | 0.443 | 0.411 | 540 |
| static_eccentricity_H | 0.667 | 0.859 | 0.751 | 540 |
| dynamic_eccentricity | 0.569 | 0.526 | 0.547 | 540 |
| broken_bar | 0.503 | 0.417 | 0.456 | 540 |
| winding_L | 0.485 | 0.557 | 0.519 | 540 |
| winding_H | 0.690 | 0.548 | 0.611 | 540 |
| voltage_unbalance_L | 0.998 | 1.000 | 0.999 | 540 |
| bearing_inner_L | 0.553 | 0.620 | 0.585 | 540 |
| bearing_inner_H | 0.566 | 0.302 | 0.394 | 540 |
| bearing_outer_L | 0.878 | 0.830 | 0.853 | 540 |
| bearing_outer_H | 0.547 | 0.622 | 0.582 | 540 |
| bearing_ball_L | 0.883 | 0.809 | 0.844 | 540 |
| bearing_ball_H | 0.894 | 0.935 | 0.914 | 540 |
| bearing_outer_H_and_inner_H | 0.980 | 0.991 | 0.985 | 540 |
| broken_bar_and_bearing_inner_H | 0.511 | 0.570 | 0.539 | 540 |
| broken_bar_and_bearing_outer_H | 0.712 | 0.687 | 0.699 | 540 |
| dynamic_eccentricity_and_bearing_inner_H | 0.697 | 0.815 | 0.751 | 540 |
| dynamic_eccentricity_and_bearing_outer_H | 0.831 | 0.813 | 0.822 | 540 |
| static_eccentricity_H_and_bearing_inner_H | 0.990 | 0.941 | 0.965 | 540 |
| static_eccentricity_H_and_bearing_outer_H | 0.882 | 0.983 | 0.930 | 540 |
| winding_H_and_bearing_inner_H | 0.805 | 0.904 | 0.852 | 540 |
| winding_H_and_bearing_outer_H | 0.977 | 0.869 | 0.920 | 540 |

Most frequent confusions (true -> predicted, count):
- static_eccentricity_L -> static_eccentricity_H: 185
- winding_H -> winding_L: 161
- dynamic_eccentricity -> bend: 156
- bearing_inner_H -> broken_bar_and_bearing_inner_H: 146
- broken_bar_and_bearing_outer_H -> bearing_outer_H: 143
- broken_bar_and_bearing_inner_H -> bearing_inner_L: 133
- health -> broken_bar: 131
- bearing_outer_H -> broken_bar_and_bearing_outer_H: 110
- bearing_inner_H -> dynamic_eccentricity_and_bearing_inner_H: 102
- bend -> static_eccentricity_L: 99

| Condition | Test accuracy | Windows |
|---|---|---|
| torque_circulation_20Nm_1000rpm | 69.0% | 1080 |
| torque_circulation_20Nm_2000rpm | 59.9% | 1080 |
| torque_circulation_20Nm_3000rpm | 70.3% | 1080 |
| torque_circulation_40Nm_1000rpm | 75.2% | 1080 |
| torque_circulation_40Nm_2000rpm | 77.3% | 1080 |
| torque_circulation_40Nm_3000rpm | 77.4% | 1080 |
| speed_circulation_20Nm_1000rpm | 58.9% | 1080 |
| speed_circulation_20Nm_2000rpm | 74.4% | 1080 |
| speed_circulation_20Nm_3000rpm | 70.2% | 1080 |
| speed_circulation_40Nm_1000rpm | 74.2% | 1080 |
| speed_circulation_40Nm_2000rpm | 73.2% | 1080 |
| speed_circulation_40Nm_3000rpm | 67.6% | 1080 |
