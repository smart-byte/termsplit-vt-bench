# VT benchmark run

Command `release`, modes stream, stream-4k, stream-64k, capture, 11 samples, 100 ms per sample target.
Load average (1 min) before 3.00, after 1.34; 16 logical CPUs.
Engine: blood 0.0.25 (store vintage #e480e909); engine tree SHA-256 aee6cf3f5ee6c027, bench driver SHA-256 735d5671d419b1af.
Checkout: not a git checkout.

## Mode `stream`

| Input | Bytes | tsvt ms | ghostty ms | alacritty ms | tsvt MiB/s | ghostty MiB/s | alacritty MiB/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| alacritty_fish_cc | 2465 | 0.0033 | 0.0127 | 0.0119 | 714.4 | 185.0 | 197.6 |
| alacritty_tmux_git_log | 12913 | 0.0147 | 0.0587 | 0.0781 | 835.3 | 209.7 | 157.7 |
| alacritty_tmux_htop | 51126 | 0.0390 | 0.1600 | 0.2416 | 1248.6 | 304.7 | 201.8 |
| alacritty_vim_24bitcolors_bce | 350752 | 0.2746 | 1.1794 | 1.4663 | 1218.1 | 283.6 | 228.1 |
| alacritty_vim_large_window_scroll | 303187 | 0.2583 | 0.9947 | 1.3026 | 1119.2 | 290.7 | 222.0 |
| alacritty_vim_simple_edit | 5061 | 0.0052 | 0.0291 | 0.0222 | 922.2 | 166.0 | 217.2 |
| alacritty_zsh_tab_completion | 433 | 0.0007 | 0.0042 | 0.0027 | 599.5 | 99.2 | 154.1 |
| vtebench_cursor_motion | 2243280 | 1.6286 | 5.5487 | 7.9380 | 1313.6 | 385.6 | 269.5 |
| vtebench_dense_cells | 6739278 | 4.9304 | 15.3611 | 23.1696 | 1303.6 | 418.4 | 277.4 |
| vtebench_light_cells | 1248390 | 0.1295 | 0.5118 | 4.6967 | 9193.1 | 2326.3 | 253.5 |
| vtebench_medium_cells | 1072566 | 1.0747 | 3.8317 | 5.1254 | 951.7 | 267.0 | 199.6 |
| vtebench_scrolling | 1572864 | 1.0297 | 12.7815 | 22.9525 | 1456.7 | 117.4 | 65.4 |
| vtebench_scrolling_bottom_region | 1572864 | 0.4849 | 15.0468 | 9.0744 | 3093.5 | 99.7 | 165.3 |
| vtebench_scrolling_bottom_small_region | 1572864 | 0.3813 | 13.3676 | 39.0501 | 3933.7 | 112.2 | 38.4 |
| vtebench_scrolling_fullscreen | 1059448 | 0.1920 | 0.4273 | 4.1066 | 5261.3 | 2364.6 | 246.0 |
| vtebench_scrolling_top_region | 1572864 | 0.6546 | 14.9572 | 72.8602 | 2291.3 | 100.3 | 20.6 |
| vtebench_scrolling_top_small_region | 1572864 | 0.5001 | 13.4853 | 38.8475 | 2999.4 | 111.2 | 38.6 |
| vtebench_sync_medium_cells | 1116918 | 1.1797 | 3.9522 | 5.8505 | 902.9 | 269.5 | 182.1 |
| vtebench_unicode | 1106384 | 0.4669 | 0.8948 | 3.4812 | 2259.9 | 1179.2 | 303.1 |
| ghostty_mixed | 4194252 | 16.5021 | 37.0518 | 38.9406 | 242.4 | 108.0 | 102.7 |
| ghostty_plain | 4194295 | 0.9556 | 3.6616 | 20.5091 | 4186.1 | 1092.4 | 195.0 |
| ghostty_styled_ascii | 4194271 | 6.8407 | 16.3055 | 23.8649 | 584.7 | 245.3 | 167.6 |
| ghostty_unicode | 4194209 | 8.4766 | 17.8194 | 35.6479 | 471.9 | 224.5 | 112.2 |
| kitty_ascii | 2097165 | 1.5100 | 3.2010 | 10.8129 | 1324.5 | 624.8 | 185.0 |
| kitty_unicode | 1897472 | 1.4451 | 2.3513 | 7.2625 | 1252.2 | 769.6 | 249.2 |
| kitty_csi | 1048638 | 2.0354 | 4.5985 | 10.1087 | 491.3 | 217.5 | 98.9 |

Ratios are medians of paired runtimes (left over right; below 1 means the left engine is faster), with 95 % bootstrap intervals of the retained pairs.

| Input | Pair | Ratio [95 % interval] | State agrees |
|---|---|---:|---|
| alacritty_fish_cc | tsvt/ghostty | 0.259 [0.256, 0.260] | yes |
| alacritty_fish_cc | tsvt/alacritty | 0.277 [0.273, 0.279] | yes |
| alacritty_fish_cc | alacritty/ghostty | 0.934 [0.927, 0.940] | yes |
| alacritty_tmux_git_log | tsvt/ghostty | 0.251 [0.250, 0.252] | yes |
| alacritty_tmux_git_log | tsvt/alacritty | 0.188 [0.188, 0.190] | yes |
| alacritty_tmux_git_log | alacritty/ghostty | 1.332 [1.321, 1.338] | yes |
| alacritty_tmux_htop | tsvt/ghostty | 0.244 [0.243, 0.249] | yes |
| alacritty_tmux_htop | tsvt/alacritty | 0.161 [0.161, 0.162] | yes |
| alacritty_tmux_htop | alacritty/ghostty | 1.513 [1.506, 1.525] | yes |
| alacritty_vim_24bitcolors_bce | tsvt/ghostty | 0.233 [0.231, 0.234] | yes |
| alacritty_vim_24bitcolors_bce | tsvt/alacritty | 0.188 [0.185, 0.190] | yes |
| alacritty_vim_24bitcolors_bce | alacritty/ghostty | 1.242 [1.232, 1.245] | yes |
| alacritty_vim_large_window_scroll | tsvt/ghostty | 0.259 [0.257, 0.263] | yes |
| alacritty_vim_large_window_scroll | tsvt/alacritty | 0.197 [0.197, 0.202] | yes |
| alacritty_vim_large_window_scroll | alacritty/ghostty | 1.304 [1.297, 1.318] | yes |
| alacritty_vim_simple_edit | tsvt/ghostty | 0.180 [0.178, 0.181] | yes |
| alacritty_vim_simple_edit | tsvt/alacritty | 0.236 [0.234, 0.237] | yes |
| alacritty_vim_simple_edit | alacritty/ghostty | 0.761 [0.753, 0.768] | yes |
| alacritty_zsh_tab_completion | tsvt/ghostty | 0.164 [0.162, 0.168] | yes |
| alacritty_zsh_tab_completion | tsvt/alacritty | 0.258 [0.252, 0.260] | yes |
| alacritty_zsh_tab_completion | alacritty/ghostty | 0.645 [0.634, 0.649] | yes |
| vtebench_cursor_motion | tsvt/ghostty | 0.293 [0.292, 0.295] | yes |
| vtebench_cursor_motion | tsvt/alacritty | 0.205 [0.204, 0.207] | yes |
| vtebench_cursor_motion | alacritty/ghostty | 1.427 [1.419, 1.446] | yes |
| vtebench_dense_cells | tsvt/ghostty | 0.323 [0.319, 0.324] | yes |
| vtebench_dense_cells | tsvt/alacritty | 0.214 [0.210, 0.216] | no (diagnostic only) |
| vtebench_dense_cells | alacritty/ghostty | 1.507 [1.505, 1.525] | no (diagnostic only) |
| vtebench_light_cells | tsvt/ghostty | 0.253 [0.252, 0.254] | yes |
| vtebench_light_cells | tsvt/alacritty | 0.028 [0.027, 0.028] | yes |
| vtebench_light_cells | alacritty/ghostty | 9.158 [9.076, 9.241] | yes |
| vtebench_medium_cells | tsvt/ghostty | 0.282 [0.279, 0.284] | yes |
| vtebench_medium_cells | tsvt/alacritty | 0.210 [0.209, 0.213] | no (diagnostic only) |
| vtebench_medium_cells | alacritty/ghostty | 1.334 [1.330, 1.351] | no (diagnostic only) |
| vtebench_scrolling | tsvt/ghostty | 0.081 [0.080, 0.081] | yes |
| vtebench_scrolling | tsvt/alacritty | 0.045 [0.043, 0.049] | yes |
| vtebench_scrolling | alacritty/ghostty | 1.737 [1.657, 1.847] | yes |
| vtebench_scrolling_bottom_region | tsvt/ghostty | 0.032 [0.032, 0.033] | yes |
| vtebench_scrolling_bottom_region | tsvt/alacritty | 0.054 [0.053, 0.054] | yes |
| vtebench_scrolling_bottom_region | alacritty/ghostty | 0.602 [0.601, 0.608] | yes |
| vtebench_scrolling_bottom_small_region | tsvt/ghostty | 0.029 [0.028, 0.029] | yes |
| vtebench_scrolling_bottom_small_region | tsvt/alacritty | 0.010 [0.010, 0.010] | yes |
| vtebench_scrolling_bottom_small_region | alacritty/ghostty | 2.922 [2.901, 2.949] | yes |
| vtebench_scrolling_fullscreen | tsvt/ghostty | 0.449 [0.447, 0.453] | yes |
| vtebench_scrolling_fullscreen | tsvt/alacritty | 0.047 [0.046, 0.047] | yes |
| vtebench_scrolling_fullscreen | alacritty/ghostty | 9.589 [9.571, 9.735] | yes |
| vtebench_scrolling_top_region | tsvt/ghostty | 0.044 [0.043, 0.044] | yes |
| vtebench_scrolling_top_region | tsvt/alacritty | 0.009 [0.009, 0.009] | yes |
| vtebench_scrolling_top_region | alacritty/ghostty | 4.875 [4.844, 4.900] | yes |
| vtebench_scrolling_top_small_region | tsvt/ghostty | 0.037 [0.037, 0.037] | yes |
| vtebench_scrolling_top_small_region | tsvt/alacritty | 0.013 [0.013, 0.013] | yes |
| vtebench_scrolling_top_small_region | alacritty/ghostty | 2.878 [2.853, 2.891] | yes |
| vtebench_sync_medium_cells | tsvt/ghostty | 0.299 [0.297, 0.300] | yes |
| vtebench_sync_medium_cells | tsvt/alacritty | 0.202 [0.201, 0.203] | no (diagnostic only) |
| vtebench_sync_medium_cells | alacritty/ghostty | 1.478 [1.476, 1.488] | no (diagnostic only) |
| vtebench_unicode | tsvt/ghostty | 0.521 [0.519, 0.523] | yes |
| vtebench_unicode | tsvt/alacritty | 0.134 [0.131, 0.135] | no (diagnostic only) |
| vtebench_unicode | alacritty/ghostty | 3.883 [3.866, 3.953] | no (diagnostic only) |
| ghostty_mixed | tsvt/ghostty | 0.446 [0.444, 0.449] | yes |
| ghostty_mixed | tsvt/alacritty | 0.422 [0.421, 0.426] | no (diagnostic only) |
| ghostty_mixed | alacritty/ghostty | 1.052 [1.049, 1.062] | no (diagnostic only) |
| ghostty_plain | tsvt/ghostty | 0.260 [0.259, 0.269] | yes |
| ghostty_plain | tsvt/alacritty | 0.047 [0.046, 0.047] | yes |
| ghostty_plain | alacritty/ghostty | 5.599 [5.574, 5.708] | yes |
| ghostty_styled_ascii | tsvt/ghostty | 0.420 [0.418, 0.421] | yes |
| ghostty_styled_ascii | tsvt/alacritty | 0.287 [0.282, 0.288] | yes |
| ghostty_styled_ascii | alacritty/ghostty | 1.463 [1.455, 1.474] | yes |
| ghostty_unicode | tsvt/ghostty | 0.477 [0.471, 0.478] | yes |
| ghostty_unicode | tsvt/alacritty | 0.238 [0.237, 0.239] | yes |
| ghostty_unicode | alacritty/ghostty | 1.995 [1.986, 2.009] | yes |
| kitty_ascii | tsvt/ghostty | 0.475 [0.468, 0.478] | yes |
| kitty_ascii | tsvt/alacritty | 0.140 [0.139, 0.141] | no (diagnostic only) |
| kitty_ascii | alacritty/ghostty | 3.383 [3.364, 3.409] | no (diagnostic only) |
| kitty_unicode | tsvt/ghostty | 0.614 [0.609, 0.619] | yes |
| kitty_unicode | tsvt/alacritty | 0.199 [0.198, 0.200] | no (diagnostic only) |
| kitty_unicode | alacritty/ghostty | 3.082 [3.055, 3.095] | no (diagnostic only) |
| kitty_csi | tsvt/ghostty | 0.443 [0.442, 0.448] | yes |
| kitty_csi | tsvt/alacritty | 0.202 [0.200, 0.203] | yes |
| kitty_csi | alacritty/ghostty | 2.201 [2.191, 2.216] | yes |

## Mode `stream-4k`

| Input | Bytes | tsvt ms | ghostty ms | alacritty ms | tsvt MiB/s | ghostty MiB/s | alacritty MiB/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| alacritty_fish_cc | 2465 | 0.0032 | 0.0128 | 0.0118 | 740.2 | 184.4 | 198.7 |
| alacritty_tmux_git_log | 12913 | 0.0147 | 0.0585 | 0.0781 | 836.0 | 210.4 | 157.7 |
| alacritty_tmux_htop | 51126 | 0.0381 | 0.1598 | 0.2425 | 1280.4 | 305.2 | 201.1 |
| alacritty_vim_24bitcolors_bce | 350752 | 0.2635 | 1.1740 | 1.4559 | 1269.4 | 284.9 | 229.8 |
| alacritty_vim_large_window_scroll | 303187 | 0.2482 | 0.9974 | 1.2984 | 1164.8 | 289.9 | 222.7 |
| alacritty_vim_simple_edit | 5061 | 0.0051 | 0.0294 | 0.0222 | 940.2 | 164.3 | 217.8 |
| alacritty_zsh_tab_completion | 433 | 0.0007 | 0.0042 | 0.0027 | 608.5 | 98.7 | 152.9 |
| vtebench_cursor_motion | 2243280 | 1.5542 | 5.5043 | 7.8758 | 1376.5 | 388.7 | 271.6 |
| vtebench_dense_cells | 6739278 | 4.7142 | 15.1732 | 23.2180 | 1363.3 | 423.6 | 276.8 |
| vtebench_light_cells | 1248390 | 0.1036 | 0.4996 | 4.6980 | 11489.3 | 2383.2 | 253.4 |
| vtebench_medium_cells | 1072566 | 1.0265 | 3.8177 | 5.1002 | 996.5 | 267.9 | 200.6 |
| vtebench_scrolling | 1572864 | 2.0422 | 12.7666 | 22.8707 | 734.5 | 117.5 | 65.6 |
| vtebench_scrolling_bottom_region | 1572864 | 0.2107 | 14.8513 | 9.0035 | 7119.2 | 101.0 | 166.6 |
| vtebench_scrolling_bottom_small_region | 1572864 | 0.1825 | 13.3749 | 39.0160 | 8219.5 | 112.2 | 38.4 |
| vtebench_scrolling_fullscreen | 1059448 | 0.1525 | 0.4042 | 4.1019 | 6623.3 | 2499.9 | 246.3 |
| vtebench_scrolling_top_region | 1572864 | 0.2441 | 14.9585 | 72.8359 | 6145.1 | 100.3 | 20.6 |
| vtebench_scrolling_top_small_region | 1572864 | 0.2031 | 13.5323 | 38.5950 | 7385.2 | 110.8 | 38.9 |
| vtebench_sync_medium_cells | 1116918 | 1.1233 | 3.9139 | 5.7068 | 948.3 | 272.2 | 186.6 |
| vtebench_unicode | 1106384 | 0.4059 | 0.8343 | 3.4580 | 2599.4 | 1264.8 | 305.1 |
| ghostty_mixed | 4194252 | 16.1977 | 36.9320 | 38.9881 | 246.9 | 108.3 | 102.6 |
| ghostty_plain | 4194295 | 0.7231 | 3.6207 | 20.5391 | 5532.0 | 1104.8 | 194.8 |
| ghostty_styled_ascii | 4194271 | 6.6914 | 16.1451 | 23.7265 | 597.8 | 247.8 | 168.6 |
| ghostty_unicode | 4194209 | 8.1578 | 17.2227 | 35.5945 | 490.3 | 232.2 | 112.4 |
| kitty_ascii | 2097165 | 1.4472 | 3.1310 | 10.7801 | 1382.0 | 638.8 | 185.5 |
| kitty_unicode | 1897472 | 1.3064 | 2.2012 | 7.2730 | 1385.1 | 822.1 | 248.8 |
| kitty_csi | 1048638 | 1.9887 | 4.5740 | 10.1178 | 502.9 | 218.6 | 98.8 |

Ratios are medians of paired runtimes (left over right; below 1 means the left engine is faster), with 95 % bootstrap intervals of the retained pairs.

| Input | Pair | Ratio [95 % interval] | State agrees |
|---|---|---:|---|
| alacritty_fish_cc | tsvt/ghostty | 0.249 [0.248, 0.253] | yes |
| alacritty_fish_cc | tsvt/alacritty | 0.272 [0.265, 0.274] | yes |
| alacritty_fish_cc | alacritty/ghostty | 0.925 [0.909, 0.931] | yes |
| alacritty_tmux_git_log | tsvt/ghostty | 0.252 [0.249, 0.253] | yes |
| alacritty_tmux_git_log | tsvt/alacritty | 0.189 [0.188, 0.190] | yes |
| alacritty_tmux_git_log | alacritty/ghostty | 1.331 [1.319, 1.335] | yes |
| alacritty_tmux_htop | tsvt/ghostty | 0.240 [0.237, 0.240] | yes |
| alacritty_tmux_htop | tsvt/alacritty | 0.157 [0.156, 0.158] | yes |
| alacritty_tmux_htop | alacritty/ghostty | 1.518 [1.513, 1.526] | yes |
| alacritty_vim_24bitcolors_bce | tsvt/ghostty | 0.224 [0.223, 0.225] | yes |
| alacritty_vim_24bitcolors_bce | tsvt/alacritty | 0.181 [0.179, 0.182] | yes |
| alacritty_vim_24bitcolors_bce | alacritty/ghostty | 1.238 [1.235, 1.245] | yes |
| alacritty_vim_large_window_scroll | tsvt/ghostty | 0.249 [0.247, 0.252] | yes |
| alacritty_vim_large_window_scroll | tsvt/alacritty | 0.191 [0.190, 0.194] | yes |
| alacritty_vim_large_window_scroll | alacritty/ghostty | 1.302 [1.290, 1.312] | yes |
| alacritty_vim_simple_edit | tsvt/ghostty | 0.176 [0.174, 0.177] | yes |
| alacritty_vim_simple_edit | tsvt/alacritty | 0.232 [0.230, 0.234] | yes |
| alacritty_vim_simple_edit | alacritty/ghostty | 0.756 [0.752, 0.760] | yes |
| alacritty_zsh_tab_completion | tsvt/ghostty | 0.162 [0.162, 0.167] | yes |
| alacritty_zsh_tab_completion | tsvt/alacritty | 0.251 [0.249, 0.255] | yes |
| alacritty_zsh_tab_completion | alacritty/ghostty | 0.647 [0.644, 0.658] | yes |
| vtebench_cursor_motion | tsvt/ghostty | 0.282 [0.281, 0.284] | yes |
| vtebench_cursor_motion | tsvt/alacritty | 0.197 [0.197, 0.198] | yes |
| vtebench_cursor_motion | alacritty/ghostty | 1.429 [1.426, 1.444] | yes |
| vtebench_dense_cells | tsvt/ghostty | 0.311 [0.309, 0.312] | yes |
| vtebench_dense_cells | tsvt/alacritty | 0.203 [0.202, 0.204] | no (diagnostic only) |
| vtebench_dense_cells | alacritty/ghostty | 1.527 [1.510, 1.534] | no (diagnostic only) |
| vtebench_light_cells | tsvt/ghostty | 0.207 [0.206, 0.212] | yes |
| vtebench_light_cells | tsvt/alacritty | 0.022 [0.022, 0.022] | yes |
| vtebench_light_cells | alacritty/ghostty | 9.417 [9.346, 9.559] | yes |
| vtebench_medium_cells | tsvt/ghostty | 0.269 [0.268, 0.271] | yes |
| vtebench_medium_cells | tsvt/alacritty | 0.201 [0.201, 0.202] | no (diagnostic only) |
| vtebench_medium_cells | alacritty/ghostty | 1.332 [1.328, 1.347] | no (diagnostic only) |
| vtebench_scrolling | tsvt/ghostty | 0.160 [0.158, 0.161] | yes |
| vtebench_scrolling | tsvt/alacritty | 0.090 [0.088, 0.092] | yes |
| vtebench_scrolling | alacritty/ghostty | 1.746 [1.708, 1.802] | yes |
| vtebench_scrolling_bottom_region | tsvt/ghostty | 0.014 [0.014, 0.015] | yes |
| vtebench_scrolling_bottom_region | tsvt/alacritty | 0.023 [0.023, 0.024] | yes |
| vtebench_scrolling_bottom_region | alacritty/ghostty | 0.606 [0.601, 0.612] | yes |
| vtebench_scrolling_bottom_small_region | tsvt/ghostty | 0.014 [0.013, 0.014] | yes |
| vtebench_scrolling_bottom_small_region | tsvt/alacritty | 0.005 [0.005, 0.005] | yes |
| vtebench_scrolling_bottom_small_region | alacritty/ghostty | 2.918 [2.897, 2.936] | yes |
| vtebench_scrolling_fullscreen | tsvt/ghostty | 0.378 [0.373, 0.380] | yes |
| vtebench_scrolling_fullscreen | tsvt/alacritty | 0.037 [0.037, 0.038] | yes |
| vtebench_scrolling_fullscreen | alacritty/ghostty | 10.140 [10.049, 10.232] | yes |
| vtebench_scrolling_top_region | tsvt/ghostty | 0.016 [0.016, 0.016] | yes |
| vtebench_scrolling_top_region | tsvt/alacritty | 0.003 [0.003, 0.003] | yes |
| vtebench_scrolling_top_region | alacritty/ghostty | 4.873 [4.829, 4.889] | yes |
| vtebench_scrolling_top_small_region | tsvt/ghostty | 0.015 [0.015, 0.015] | yes |
| vtebench_scrolling_top_small_region | tsvt/alacritty | 0.005 [0.005, 0.005] | yes |
| vtebench_scrolling_top_small_region | alacritty/ghostty | 2.851 [2.841, 2.870] | yes |
| vtebench_sync_medium_cells | tsvt/ghostty | 0.288 [0.286, 0.289] | yes |
| vtebench_sync_medium_cells | tsvt/alacritty | 0.197 [0.196, 0.198] | no (diagnostic only) |
| vtebench_sync_medium_cells | alacritty/ghostty | 1.456 [1.446, 1.461] | no (diagnostic only) |
| vtebench_unicode | tsvt/ghostty | 0.487 [0.484, 0.487] | yes |
| vtebench_unicode | tsvt/alacritty | 0.117 [0.117, 0.118] | no (diagnostic only) |
| vtebench_unicode | alacritty/ghostty | 4.141 [4.113, 4.168] | no (diagnostic only) |
| ghostty_mixed | tsvt/ghostty | 0.441 [0.432, 0.442] | yes |
| ghostty_mixed | tsvt/alacritty | 0.416 [0.414, 0.418] | no (diagnostic only) |
| ghostty_mixed | alacritty/ghostty | 1.056 [1.046, 1.063] | no (diagnostic only) |
| ghostty_plain | tsvt/ghostty | 0.201 [0.199, 0.206] | yes |
| ghostty_plain | tsvt/alacritty | 0.035 [0.035, 0.036] | yes |
| ghostty_plain | alacritty/ghostty | 5.675 [5.631, 5.752] | yes |
| ghostty_styled_ascii | tsvt/ghostty | 0.414 [0.411, 0.419] | yes |
| ghostty_styled_ascii | tsvt/alacritty | 0.283 [0.280, 0.284] | yes |
| ghostty_styled_ascii | alacritty/ghostty | 1.469 [1.461, 1.478] | yes |
| ghostty_unicode | tsvt/ghostty | 0.475 [0.470, 0.476] | yes |
| ghostty_unicode | tsvt/alacritty | 0.229 [0.228, 0.230] | yes |
| ghostty_unicode | alacritty/ghostty | 2.063 [2.060, 2.077] | yes |
| kitty_ascii | tsvt/ghostty | 0.462 [0.458, 0.465] | yes |
| kitty_ascii | tsvt/alacritty | 0.134 [0.132, 0.135] | no (diagnostic only) |
| kitty_ascii | alacritty/ghostty | 3.449 [3.431, 3.469] | no (diagnostic only) |
| kitty_unicode | tsvt/ghostty | 0.591 [0.588, 0.596] | yes |
| kitty_unicode | tsvt/alacritty | 0.180 [0.178, 0.181] | no (diagnostic only) |
| kitty_unicode | alacritty/ghostty | 3.307 [3.285, 3.326] | no (diagnostic only) |
| kitty_csi | tsvt/ghostty | 0.436 [0.432, 0.438] | yes |
| kitty_csi | tsvt/alacritty | 0.197 [0.195, 0.198] | yes |
| kitty_csi | alacritty/ghostty | 2.219 [2.197, 2.224] | yes |

## Mode `stream-64k`

| Input | Bytes | tsvt ms | ghostty ms | alacritty ms | tsvt MiB/s | ghostty MiB/s | alacritty MiB/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| alacritty_fish_cc | 2465 | 0.0032 | 0.0128 | 0.0120 | 733.1 | 184.0 | 195.2 |
| alacritty_tmux_git_log | 12913 | 0.0150 | 0.0587 | 0.0779 | 819.1 | 209.6 | 158.0 |
| alacritty_tmux_htop | 51126 | 0.0379 | 0.1598 | 0.2419 | 1286.7 | 305.1 | 201.6 |
| alacritty_vim_24bitcolors_bce | 350752 | 0.2574 | 1.1737 | 1.4608 | 1299.5 | 285.0 | 229.0 |
| alacritty_vim_large_window_scroll | 303187 | 0.2427 | 0.9949 | 1.2947 | 1191.4 | 290.6 | 223.3 |
| alacritty_vim_simple_edit | 5061 | 0.0051 | 0.0289 | 0.0222 | 938.1 | 166.9 | 217.8 |
| alacritty_zsh_tab_completion | 433 | 0.0007 | 0.0041 | 0.0027 | 601.8 | 99.7 | 153.7 |
| vtebench_cursor_motion | 2243280 | 1.5292 | 5.5362 | 7.9084 | 1399.0 | 386.4 | 270.5 |
| vtebench_dense_cells | 6739278 | 4.5875 | 15.2012 | 23.0646 | 1401.0 | 422.8 | 278.7 |
| vtebench_light_cells | 1248390 | 0.0950 | 0.4940 | 4.6939 | 12533.4 | 2410.1 | 253.6 |
| vtebench_medium_cells | 1072566 | 1.0128 | 3.8146 | 5.0991 | 1010.0 | 268.1 | 200.6 |
| vtebench_scrolling | 1572864 | 2.2668 | 12.8076 | 23.2557 | 661.7 | 117.1 | 64.5 |
| vtebench_scrolling_bottom_region | 1572864 | 0.6779 | 15.1603 | 9.0453 | 2212.7 | 98.9 | 165.8 |
| vtebench_scrolling_bottom_small_region | 1572864 | 0.6712 | 13.3307 | 38.7585 | 2234.7 | 112.5 | 38.7 |
| vtebench_scrolling_fullscreen | 1059448 | 0.1426 | 0.3994 | 4.0856 | 7086.7 | 2529.8 | 247.3 |
| vtebench_scrolling_top_region | 1572864 | 0.7327 | 15.0377 | 73.0559 | 2047.2 | 99.7 | 20.5 |
| vtebench_scrolling_top_small_region | 1572864 | 0.6795 | 13.5803 | 38.8496 | 2207.4 | 110.5 | 38.6 |
| vtebench_sync_medium_cells | 1116918 | 1.1073 | 3.9117 | 5.5456 | 961.9 | 272.3 | 192.1 |
| vtebench_unicode | 1106384 | 0.3889 | 0.8328 | 3.4573 | 2713.4 | 1266.9 | 305.2 |
| ghostty_mixed | 4194252 | 16.1184 | 36.7524 | 38.9252 | 248.2 | 108.8 | 102.8 |
| ghostty_plain | 4194295 | 0.6662 | 3.6064 | 20.5004 | 6004.4 | 1109.1 | 195.1 |
| ghostty_styled_ascii | 4194271 | 6.6590 | 16.1637 | 23.7634 | 600.7 | 247.5 | 168.3 |
| ghostty_unicode | 4194209 | 8.0255 | 17.1438 | 35.5969 | 498.4 | 233.3 | 112.4 |
| kitty_ascii | 2097165 | 1.4422 | 3.1200 | 10.8107 | 1386.8 | 641.0 | 185.0 |
| kitty_unicode | 1897472 | 1.2563 | 2.2035 | 7.2565 | 1440.4 | 821.2 | 249.4 |
| kitty_csi | 1048638 | 1.9664 | 4.5650 | 10.0709 | 508.6 | 219.1 | 99.3 |

Ratios are medians of paired runtimes (left over right; below 1 means the left engine is faster), with 95 % bootstrap intervals of the retained pairs.

| Input | Pair | Ratio [95 % interval] | State agrees |
|---|---|---:|---|
| alacritty_fish_cc | tsvt/ghostty | 0.250 [0.248, 0.252] | yes |
| alacritty_fish_cc | tsvt/alacritty | 0.266 [0.263, 0.270] | yes |
| alacritty_fish_cc | alacritty/ghostty | 0.934 [0.920, 0.946] | yes |
| alacritty_tmux_git_log | tsvt/ghostty | 0.255 [0.253, 0.257] | yes |
| alacritty_tmux_git_log | tsvt/alacritty | 0.192 [0.191, 0.194] | yes |
| alacritty_tmux_git_log | alacritty/ghostty | 1.328 [1.324, 1.333] | yes |
| alacritty_tmux_htop | tsvt/ghostty | 0.239 [0.236, 0.240] | yes |
| alacritty_tmux_htop | tsvt/alacritty | 0.157 [0.156, 0.159] | yes |
| alacritty_tmux_htop | alacritty/ghostty | 1.515 [1.509, 1.526] | yes |
| alacritty_vim_24bitcolors_bce | tsvt/ghostty | 0.219 [0.218, 0.220] | yes |
| alacritty_vim_24bitcolors_bce | tsvt/alacritty | 0.177 [0.174, 0.178] | yes |
| alacritty_vim_24bitcolors_bce | alacritty/ghostty | 1.249 [1.233, 1.258] | yes |
| alacritty_vim_large_window_scroll | tsvt/ghostty | 0.243 [0.242, 0.246] | yes |
| alacritty_vim_large_window_scroll | tsvt/alacritty | 0.187 [0.185, 0.188] | yes |
| alacritty_vim_large_window_scroll | alacritty/ghostty | 1.307 [1.292, 1.317] | yes |
| alacritty_vim_simple_edit | tsvt/ghostty | 0.178 [0.176, 0.179] | yes |
| alacritty_vim_simple_edit | tsvt/alacritty | 0.232 [0.230, 0.234] | yes |
| alacritty_vim_simple_edit | alacritty/ghostty | 0.767 [0.754, 0.770] | yes |
| alacritty_zsh_tab_completion | tsvt/ghostty | 0.166 [0.164, 0.167] | yes |
| alacritty_zsh_tab_completion | tsvt/alacritty | 0.254 [0.253, 0.262] | yes |
| alacritty_zsh_tab_completion | alacritty/ghostty | 0.638 [0.637, 0.662] | yes |
| vtebench_cursor_motion | tsvt/ghostty | 0.276 [0.274, 0.277] | yes |
| vtebench_cursor_motion | tsvt/alacritty | 0.193 [0.191, 0.194] | yes |
| vtebench_cursor_motion | alacritty/ghostty | 1.428 [1.418, 1.435] | yes |
| vtebench_dense_cells | tsvt/ghostty | 0.302 [0.298, 0.302] | yes |
| vtebench_dense_cells | tsvt/alacritty | 0.199 [0.197, 0.200] | no (diagnostic only) |
| vtebench_dense_cells | alacritty/ghostty | 1.514 [1.506, 1.520] | no (diagnostic only) |
| vtebench_light_cells | tsvt/ghostty | 0.193 [0.191, 0.196] | yes |
| vtebench_light_cells | tsvt/alacritty | 0.020 [0.020, 0.020] | yes |
| vtebench_light_cells | alacritty/ghostty | 9.504 [9.334, 9.660] | yes |
| vtebench_medium_cells | tsvt/ghostty | 0.266 [0.263, 0.269] | yes |
| vtebench_medium_cells | tsvt/alacritty | 0.199 [0.198, 0.200] | no (diagnostic only) |
| vtebench_medium_cells | alacritty/ghostty | 1.338 [1.333, 1.346] | no (diagnostic only) |
| vtebench_scrolling | tsvt/ghostty | 0.178 [0.176, 0.178] | yes |
| vtebench_scrolling | tsvt/alacritty | 0.097 [0.094, 0.102] | yes |
| vtebench_scrolling | alacritty/ghostty | 1.814 [1.770, 1.887] | yes |
| vtebench_scrolling_bottom_region | tsvt/ghostty | 0.045 [0.044, 0.045] | yes |
| vtebench_scrolling_bottom_region | tsvt/alacritty | 0.075 [0.074, 0.075] | yes |
| vtebench_scrolling_bottom_region | alacritty/ghostty | 0.604 [0.597, 0.608] | yes |
| vtebench_scrolling_bottom_small_region | tsvt/ghostty | 0.050 [0.050, 0.051] | yes |
| vtebench_scrolling_bottom_small_region | tsvt/alacritty | 0.017 [0.017, 0.017] | yes |
| vtebench_scrolling_bottom_small_region | alacritty/ghostty | 2.910 [2.894, 2.935] | yes |
| vtebench_scrolling_fullscreen | tsvt/ghostty | 0.357 [0.352, 0.359] | yes |
| vtebench_scrolling_fullscreen | tsvt/alacritty | 0.035 [0.035, 0.035] | yes |
| vtebench_scrolling_fullscreen | alacritty/ghostty | 10.230 [10.127, 10.298] | yes |
| vtebench_scrolling_top_region | tsvt/ghostty | 0.049 [0.049, 0.049] | yes |
| vtebench_scrolling_top_region | tsvt/alacritty | 0.010 [0.010, 0.010] | yes |
| vtebench_scrolling_top_region | alacritty/ghostty | 4.860 [4.845, 4.897] | yes |
| vtebench_scrolling_top_small_region | tsvt/ghostty | 0.050 [0.050, 0.050] | yes |
| vtebench_scrolling_top_small_region | tsvt/alacritty | 0.018 [0.017, 0.018] | yes |
| vtebench_scrolling_top_small_region | alacritty/ghostty | 2.853 [2.818, 2.872] | yes |
| vtebench_sync_medium_cells | tsvt/ghostty | 0.285 [0.282, 0.286] | yes |
| vtebench_sync_medium_cells | tsvt/alacritty | 0.200 [0.198, 0.201] | no (diagnostic only) |
| vtebench_sync_medium_cells | alacritty/ghostty | 1.423 [1.407, 1.429] | no (diagnostic only) |
| vtebench_unicode | tsvt/ghostty | 0.466 [0.464, 0.470] | yes |
| vtebench_unicode | tsvt/alacritty | 0.112 [0.112, 0.114] | no (diagnostic only) |
| vtebench_unicode | alacritty/ghostty | 4.153 [4.120, 4.182] | no (diagnostic only) |
| ghostty_mixed | tsvt/ghostty | 0.438 [0.435, 0.439] | yes |
| ghostty_mixed | tsvt/alacritty | 0.414 [0.411, 0.417] | no (diagnostic only) |
| ghostty_mixed | alacritty/ghostty | 1.059 [1.051, 1.068] | no (diagnostic only) |
| ghostty_plain | tsvt/ghostty | 0.187 [0.182, 0.188] | yes |
| ghostty_plain | tsvt/alacritty | 0.032 [0.032, 0.033] | yes |
| ghostty_plain | alacritty/ghostty | 5.687 [5.638, 5.745] | yes |
| ghostty_styled_ascii | tsvt/ghostty | 0.412 [0.411, 0.413] | yes |
| ghostty_styled_ascii | tsvt/alacritty | 0.280 [0.279, 0.283] | yes |
| ghostty_styled_ascii | alacritty/ghostty | 1.471 [1.455, 1.473] | yes |
| ghostty_unicode | tsvt/ghostty | 0.468 [0.466, 0.470] | yes |
| ghostty_unicode | tsvt/alacritty | 0.225 [0.225, 0.226] | yes |
| ghostty_unicode | alacritty/ghostty | 2.077 [2.065, 2.078] | yes |
| kitty_ascii | tsvt/ghostty | 0.463 [0.458, 0.467] | yes |
| kitty_ascii | tsvt/alacritty | 0.133 [0.132, 0.134] | no (diagnostic only) |
| kitty_ascii | alacritty/ghostty | 3.472 [3.438, 3.491] | no (diagnostic only) |
| kitty_unicode | tsvt/ghostty | 0.573 [0.567, 0.576] | yes |
| kitty_unicode | tsvt/alacritty | 0.173 [0.173, 0.174] | no (diagnostic only) |
| kitty_unicode | alacritty/ghostty | 3.296 [3.276, 3.314] | no (diagnostic only) |
| kitty_csi | tsvt/ghostty | 0.432 [0.429, 0.433] | yes |
| kitty_csi | tsvt/alacritty | 0.195 [0.193, 0.196] | yes |
| kitty_csi | alacritty/ghostty | 2.219 [2.211, 2.224] | yes |

## Mode `capture`

| Input | Bytes | tsvt ms | ghostty ms | alacritty ms | tsvt MiB/s | ghostty MiB/s | alacritty MiB/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| alacritty_fish_cc | 2465 | 0.0044 | 0.0155 | - | 537.1 | 152.1 | - |
| alacritty_tmux_git_log | 12913 | 0.0175 | 0.0617 | - | 704.7 | 199.4 | - |
| alacritty_tmux_htop | 51126 | 0.0460 | 0.1662 | - | 1060.0 | 293.4 | - |
| alacritty_vim_24bitcolors_bce | 350752 | 0.4793 | 1.2950 | - | 697.8 | 258.3 | - |
| alacritty_vim_large_window_scroll | 303187 | 0.4038 | 1.0868 | - | 716.0 | 266.0 | - |
| alacritty_vim_simple_edit | 5061 | 0.0076 | 0.0319 | - | 638.7 | 151.3 | - |
| alacritty_zsh_tab_completion | 433 | 0.0013 | 0.0058 | - | 320.4 | 71.6 | - |
| vtebench_cursor_motion | 2243280 | 1.8443 | 5.7587 | - | 1160.0 | 371.5 | - |
| vtebench_dense_cells | 6739278 | 6.3077 | 15.9920 | - | 1018.9 | 401.9 | - |
| vtebench_light_cells | 1248390 | 0.2691 | 0.6622 | - | 4423.8 | 1797.8 | - |
| vtebench_medium_cells | 1072566 | 1.3732 | 4.1878 | - | 744.9 | 244.3 | - |
| vtebench_scrolling | 1572864 | 1.1249 | 13.0601 | - | 1333.4 | 114.9 | - |
| vtebench_scrolling_bottom_region | 1572864 | 0.5940 | 15.6662 | - | 2525.2 | 95.7 | - |
| vtebench_scrolling_bottom_small_region | 1572864 | 0.4541 | 13.6600 | - | 3303.3 | 109.8 | - |
| vtebench_scrolling_fullscreen | 1059448 | 0.3326 | 0.5610 | - | 3037.8 | 1801.0 | - |
| vtebench_scrolling_top_region | 1572864 | 0.7473 | 15.2857 | - | 2007.4 | 98.1 | - |
| vtebench_scrolling_top_small_region | 1572864 | 0.5645 | 13.7177 | - | 2657.2 | 109.3 | - |
| vtebench_sync_medium_cells | 1116918 | 1.4916 | 4.2981 | - | 714.1 | 247.8 | - |
| vtebench_unicode | 1106384 | 0.7889 | 1.0632 | - | 1337.5 | 992.4 | - |
| ghostty_mixed | 4194252 | 19.8634 | 42.6740 | - | 201.4 | 93.7 | - |
| ghostty_plain | 4194295 | 1.4859 | 4.1460 | - | 2691.9 | 964.8 | - |
| ghostty_styled_ascii | 4194271 | 9.9525 | 20.0713 | - | 401.9 | 199.3 | - |
| ghostty_unicode | 4194209 | 12.1787 | 22.5886 | - | 328.4 | 177.1 | - |
| kitty_ascii | 2097165 | 1.7844 | 3.4625 | - | 1120.8 | 577.6 | - |
| kitty_unicode | 1897472 | 1.9145 | 2.6845 | - | 945.2 | 674.1 | - |
| kitty_csi | 1048638 | 2.0937 | 4.6964 | - | 477.7 | 212.9 | - |

Ratios are medians of paired runtimes (left over right; below 1 means the left engine is faster), with 95 % bootstrap intervals of the retained pairs.

| Input | Pair | Ratio [95 % interval] | State agrees |
|---|---|---:|---|
| alacritty_fish_cc | tsvt/ghostty | 0.284 [0.283, 0.287] | yes |
| alacritty_tmux_git_log | tsvt/ghostty | 0.283 [0.280, 0.285] | yes |
| alacritty_tmux_htop | tsvt/ghostty | 0.276 [0.274, 0.279] | yes |
| alacritty_vim_24bitcolors_bce | tsvt/ghostty | 0.370 [0.369, 0.373] | yes |
| alacritty_vim_large_window_scroll | tsvt/ghostty | 0.371 [0.369, 0.373] | yes |
| alacritty_vim_simple_edit | tsvt/ghostty | 0.236 [0.234, 0.238] | yes |
| alacritty_zsh_tab_completion | tsvt/ghostty | 0.224 [0.221, 0.227] | yes |
| vtebench_cursor_motion | tsvt/ghostty | 0.321 [0.319, 0.321] | yes |
| vtebench_dense_cells | tsvt/ghostty | 0.395 [0.393, 0.397] | yes |
| vtebench_light_cells | tsvt/ghostty | 0.406 [0.403, 0.411] | yes |
| vtebench_medium_cells | tsvt/ghostty | 0.328 [0.326, 0.331] | yes |
| vtebench_scrolling | tsvt/ghostty | 0.086 [0.086, 0.086] | yes |
| vtebench_scrolling_bottom_region | tsvt/ghostty | 0.038 [0.038, 0.039] | yes |
| vtebench_scrolling_bottom_small_region | tsvt/ghostty | 0.033 [0.033, 0.034] | yes |
| vtebench_scrolling_fullscreen | tsvt/ghostty | 0.597 [0.586, 0.599] | yes |
| vtebench_scrolling_top_region | tsvt/ghostty | 0.049 [0.049, 0.049] | yes |
| vtebench_scrolling_top_small_region | tsvt/ghostty | 0.041 [0.041, 0.041] | yes |
| vtebench_sync_medium_cells | tsvt/ghostty | 0.346 [0.344, 0.348] | yes |
| vtebench_unicode | tsvt/ghostty | 0.741 [0.739, 0.745] | yes |
| ghostty_mixed | tsvt/ghostty | 0.465 [0.464, 0.468] | yes |
| ghostty_plain | tsvt/ghostty | 0.359 [0.351, 0.361] | yes |
| ghostty_styled_ascii | tsvt/ghostty | 0.495 [0.493, 0.497] | yes |
| ghostty_unicode | tsvt/ghostty | 0.539 [0.538, 0.542] | yes |
| kitty_ascii | tsvt/ghostty | 0.514 [0.509, 0.518] | yes |
| kitty_unicode | tsvt/ghostty | 0.713 [0.710, 0.715] | yes |
| kitty_csi | tsvt/ghostty | 0.446 [0.441, 0.449] | yes |

## Summary per mode

Geometric means over the cases of each mode. Rates of an engine and ratios are over the comparable inputs only: an input whose pair with that engine is diagnostic is listed as excluded in the JSON summary. The range is the smallest and the largest ratio of the cases.

### Mode `stream` (26 cases)

| Engine | Inputs | Geometric mean MiB/s | Excluded |
|---|---:|---:|---|
| tsvt | 19 | 1508.5 | ghostty_mixed, kitty_ascii, kitty_unicode, vtebench_dense_cells, vtebench_medium_cells, vtebench_sync_medium_cells, vtebench_unicode |
| ghostty | 19 | 257.8 | ghostty_mixed, kitty_ascii, kitty_unicode, vtebench_dense_cells, vtebench_medium_cells, vtebench_sync_medium_cells, vtebench_unicode |
| alacritty | 19 | 132.6 | ghostty_mixed, kitty_ascii, kitty_unicode, vtebench_dense_cells, vtebench_medium_cells, vtebench_sync_medium_cells, vtebench_unicode |

| Pair | Comparable | Diagnostic | Geometric mean ratio | Range |
|---|---:|---:|---:|---|
| alacritty/ghostty | 19 | 7 | 1.938 | 0.602 to 9.589 |
| tsvt/alacritty | 19 | 7 | 0.088 | 0.009 to 0.287 |
| tsvt/ghostty | 26 | 0 | 0.216 | 0.029 to 0.614 |

### Mode `stream-4k` (26 cases)

| Engine | Inputs | Geometric mean MiB/s | Excluded |
|---|---:|---:|---|
| tsvt | 19 | 1843.7 | ghostty_mixed, kitty_ascii, kitty_unicode, vtebench_dense_cells, vtebench_medium_cells, vtebench_sync_medium_cells, vtebench_unicode |
| ghostty | 19 | 259.8 | ghostty_mixed, kitty_ascii, kitty_unicode, vtebench_dense_cells, vtebench_medium_cells, vtebench_sync_medium_cells, vtebench_unicode |
| alacritty | 19 | 132.9 | ghostty_mixed, kitty_ascii, kitty_unicode, vtebench_dense_cells, vtebench_medium_cells, vtebench_sync_medium_cells, vtebench_unicode |

| Pair | Comparable | Diagnostic | Geometric mean ratio | Range |
|---|---:|---:|---:|---|
| alacritty/ghostty | 19 | 7 | 1.952 | 0.606 to 10.140 |
| tsvt/alacritty | 19 | 7 | 0.072 | 0.003 to 0.283 |
| tsvt/ghostty | 26 | 0 | 0.186 | 0.014 to 0.591 |

### Mode `stream-64k` (26 cases)

| Engine | Inputs | Geometric mean MiB/s | Excluded |
|---|---:|---:|---|
| tsvt | 19 | 1448.0 | ghostty_mixed, kitty_ascii, kitty_unicode, vtebench_dense_cells, vtebench_medium_cells, vtebench_sync_medium_cells, vtebench_unicode |
| ghostty | 19 | 260.1 | ghostty_mixed, kitty_ascii, kitty_unicode, vtebench_dense_cells, vtebench_medium_cells, vtebench_sync_medium_cells, vtebench_unicode |
| alacritty | 19 | 132.7 | ghostty_mixed, kitty_ascii, kitty_unicode, vtebench_dense_cells, vtebench_medium_cells, vtebench_sync_medium_cells, vtebench_unicode |

| Pair | Comparable | Diagnostic | Geometric mean ratio | Range |
|---|---:|---:|---:|---|
| alacritty/ghostty | 19 | 7 | 1.959 | 0.604 to 10.230 |
| tsvt/alacritty | 19 | 7 | 0.092 | 0.010 to 0.280 |
| tsvt/ghostty | 26 | 0 | 0.221 | 0.045 to 0.573 |

### Mode `capture` (26 cases)

| Engine | Inputs | Geometric mean MiB/s | Excluded |
|---|---:|---:|---|
| tsvt | 26 | 999.8 | - |
| ghostty | 26 | 260.7 | - |
| alacritty | 0 | - | - |

| Pair | Comparable | Diagnostic | Geometric mean ratio | Range |
|---|---:|---:|---:|---|
| tsvt/ghostty | 26 | 0 | 0.261 | 0.033 to 0.741 |

## Shared libraries

| Library | Bytes |
|---|---:|
| TermSplit VT | 1809376 |
| libghostty-vt | 2299608 |
