# Rounded clip parent-tail V1: independent isolated packing measurement

Status: phase GO for native investigation only; product HOLD. The zero-clip projected loop shows directional adverse cost (cold +1.34 ns CPU; warm +0.85 ns), not hidden. No native render, GPU, FPS, PSS, whole-product speed or accepted-patch claim. Actual native scene with zero clips still needs independent ordinary control. The candidate removes SmallVec initialization from the real frame traversal, whereas this projection is an event loop; the fixture cannot adjudicate the native effect.

Base Desktop 413174aefabab1876ab9712aee37a784cf59a40e. Exact two-file standalone candidate patch SHA256 225c06a8251722a40020550d05b5ed666f1d986908c3bdc58f45948ffc93b489. Clip 48 bytes; 8-byte ranges; 4-byte flag words. Actual projected repr+fields, exact packing operations, exact SmallVec 1.16.3, but no Pod markers or native renderer graph. Counts concern requested allocator memory, not PSS/RSS. Independent static reader verified all 51 frozen stage inputs, all 1960 raw records and all four completed stage hashes, 28 cases each, exact arms/scheduling/witness/semantic/lens, CPU clock arithmetic and child cleanup, capacity and release-to-preparation baseline. All four repeats per arm and count case identical after baseline subtraction. Timings: separate System binaries, CPU5 child/harness4, true live negative process clock sampled at READY/DONE. Wall measured packing loop; CPU includes handshake bracket overhead. Per-call medians in ns, paired % median B versus mean of two adjacent A runs, A/A median and max spread, B better/worse than both A counts of 9. Negative paired percentage is faster. Cold means new output vectors; warm means retained capacities. 27/28 cases faster in both measures cold/warm; flat adverse. No rerun, retune or publish.

## timing-cold
| Case | Metric | A ns | B ns | Paired % | A/A median % | A/A max % | B wins/losses /9 |
|---|---|---:|---:|---:|---:|---:|---:|
| flat | cpu_ns | 7.617 | 8.952 | 20.855 | 8.202 | 19.736 | 0/7 |
| flat | wall_ns | 6.456 | 7.812 | 22.274 | 8.654 | 24.513 | 0/7 |
| root-one | cpu_ns | 43.409 | 39.853 | -7.335 | 4.692 | 28.898 | 8/0 |
| root-one | wall_ns | 41.795 | 39.012 | -6.622 | 4.404 | 30.037 | 8/0 |
| root-two | cpu_ns | 53.172 | 43.979 | -16.016 | 7.572 | 33.601 | 8/0 |
| root-two | wall_ns | 50.902 | 42.666 | -16.322 | 9.998 | 32.307 | 8/0 |
| roots8 | cpu_ns | 186.654 | 134.481 | -28.886 | 12.917 | 79.405 | 9/0 |
| roots8 | wall_ns | 183.353 | 130.175 | -29.368 | 13.781 | 79.821 | 9/0 |
| roots64 | cpu_ns | 1068.372 | 708.307 | -33.338 | 9.044 | 24.599 | 8/1 |
| roots64 | wall_ns | 1038.586 | 679.806 | -34.590 | 9.022 | 20.376 | 8/1 |
| roots512 | cpu_ns | 7670.828 | 3559.383 | -52.243 | 7.190 | 19.228 | 9/0 |
| roots512 | wall_ns | 7427.348 | 3402.563 | -52.833 | 7.616 | 19.462 | 9/0 |
| chain2 | cpu_ns | 55.453 | 48.725 | -14.241 | 3.712 | 16.060 | 6/1 |
| chain2 | wall_ns | 53.965 | 46.967 | -13.921 | 4.210 | 16.944 | 6/1 |
| chain4 | cpu_ns | 144.628 | 58.835 | -61.590 | 5.376 | 36.126 | 9/0 |
| chain4 | wall_ns | 142.792 | 55.878 | -62.562 | 5.295 | 36.115 | 9/0 |
| chain8 | cpu_ns | 400.334 | 150.799 | -63.644 | 4.624 | 39.659 | 9/0 |
| chain8 | wall_ns | 394.664 | 144.649 | -64.663 | 4.469 | 40.275 | 9/0 |
| chain16 | cpu_ns | 635.238 | 290.423 | -54.887 | 5.966 | 46.033 | 9/0 |
| chain16 | wall_ns | 627.007 | 276.755 | -56.048 | 4.984 | 46.497 | 9/0 |
| chain32 | cpu_ns | 1307.559 | 638.151 | -50.896 | 1.595 | 12.891 | 9/0 |
| chain32 | wall_ns | 1282.304 | 611.815 | -51.784 | 1.488 | 13.351 | 9/0 |
| chain100 | cpu_ns | 9677.313 | 1975.063 | -79.330 | 4.996 | 17.941 | 9/0 |
| chain100 | wall_ns | 9520.314 | 1845.117 | -80.815 | 5.070 | 17.717 | 9/0 |
| star1 | cpu_ns | 55.253 | 46.134 | -18.496 | 6.160 | 36.284 | 9/0 |
| star1 | wall_ns | 54.232 | 43.938 | -19.254 | 6.445 | 37.613 | 9/0 |
| star2 | cpu_ns | 99.328 | 64.767 | -38.548 | 3.354 | 9.337 | 9/0 |
| star2 | wall_ns | 96.565 | 63.103 | -41.325 | 2.685 | 9.521 | 9/0 |
| star8 | cpu_ns | 318.913 | 242.037 | -24.454 | 6.522 | 16.364 | 9/0 |
| star8 | wall_ns | 314.816 | 237.849 | -24.427 | 6.475 | 16.191 | 9/0 |
| star64 | cpu_ns | 1351.583 | 1058.307 | -23.862 | 6.285 | 57.421 | 9/0 |
| star64 | wall_ns | 1327.033 | 1022.119 | -24.456 | 6.420 | 57.815 | 9/0 |
| branch-reentry | cpu_ns | 647.332 | 473.156 | -29.879 | 4.042 | 23.990 | 8/1 |
| branch-reentry | wall_ns | 630.712 | 426.618 | -30.744 | 4.049 | 23.900 | 9/0 |
| identical-sibling-roots | cpu_ns | 52.665 | 44.087 | -17.271 | 9.091 | 17.859 | 8/0 |
| identical-sibling-roots | wall_ns | 51.234 | 42.740 | -17.913 | 10.341 | 18.943 | 8/0 |
| forest8x32 | cpu_ns | 10233.688 | 3700.461 | -64.005 | 8.575 | 23.636 | 9/0 |
| forest8x32 | wall_ns | 9915.730 | 3422.273 | -65.546 | 7.278 | 23.929 | 9/0 |
| forest100x32 | cpu_ns | 236915.703 | 70990.063 | -69.974 | 3.777 | 30.162 | 9/0 |
| forest100x32 | wall_ns | 235404.688 | 69482.875 | -70.290 | 3.546 | 29.262 | 9/0 |
| balanced-binary6 | cpu_ns | 1437.664 | 1102.636 | -23.147 | 18.430 | 28.198 | 7/1 |
| balanced-binary6 | wall_ns | 1396.387 | 1069.016 | -22.708 | 18.928 | 27.652 | 8/1 |
| special-bits | cpu_ns | 101.647 | 57.831 | -42.932 | 6.235 | 26.434 | 9/0 |
| special-bits | wall_ns | 99.469 | 55.857 | -44.198 | 5.488 | 23.973 | 9/0 |
| root-one-flags16 | cpu_ns | 71.515 | 64.224 | -18.641 | 12.306 | 110.135 | 6/1 |
| root-one-flags16 | wall_ns | 70.168 | 62.912 | -18.737 | 12.731 | 111.356 | 6/1 |
| roots512-flags256 | cpu_ns | 29227.609 | 21818.008 | -25.614 | 7.671 | 58.697 | 9/0 |
| roots512-flags256 | wall_ns | 28923.789 | 21351.945 | -25.840 | 7.977 | 59.233 | 9/0 |
| chain32-flags256 | cpu_ns | 1632.947 | 803.449 | -51.767 | 11.052 | 57.922 | 8/1 |
| chain32-flags256 | wall_ns | 1596.392 | 760.128 | -52.721 | 10.640 | 58.366 | 8/1 |
| branch-reentry-flags1024 | cpu_ns | 901.237 | 753.414 | -13.514 | 11.798 | 76.641 | 7/0 |
| branch-reentry-flags1024 | wall_ns | 852.736 | 715.179 | -14.824 | 9.807 | 79.869 | 7/0 |
| chain100-flags16 | cpu_ns | 9811.982 | 2114.582 | -78.608 | 8.784 | 18.537 | 9/0 |
| chain100-flags16 | wall_ns | 9600.699 | 1921.254 | -80.091 | 10.116 | 19.349 | 9/0 |
| roots-then-chain32 | cpu_ns | 1722.380 | 836.493 | -51.593 | 7.537 | 31.916 | 9/0 |
| roots-then-chain32 | wall_ns | 1675.418 | 794.437 | -52.155 | 7.132 | 33.037 | 9/0 |
## timing-warm
| Case | Metric | A ns | B ns | Paired % | A/A median % | A/A max % | B wins/losses /9 |
|---|---|---:|---:|---:|---:|---:|---:|
| flat | cpu_ns | 5.459 | 6.314 | 10.853 | 18.704 | 64.613 | 0/5 |
| flat | wall_ns | 4.479 | 5.178 | 15.156 | 6.143 | 30.482 | 0/6 |
| root-one | cpu_ns | 16.080 | 11.366 | -31.273 | 12.124 | 48.135 | 9/0 |
| root-one | wall_ns | 15.247 | 10.319 | -32.279 | 15.087 | 48.743 | 9/0 |
| root-two | cpu_ns | 27.695 | 15.139 | -45.705 | 15.190 | 61.923 | 9/0 |
| root-two | wall_ns | 26.088 | 14.014 | -43.521 | 10.301 | 60.256 | 9/0 |
| roots8 | cpu_ns | 98.158 | 43.136 | -55.598 | 11.109 | 22.554 | 9/0 |
| roots8 | wall_ns | 94.753 | 38.635 | -61.239 | 11.663 | 22.267 | 9/0 |
| roots64 | cpu_ns | 853.432 | 307.148 | -63.476 | 2.406 | 13.265 | 9/0 |
| roots64 | wall_ns | 827.407 | 286.045 | -64.848 | 1.063 | 13.292 | 9/0 |
| roots512 | cpu_ns | 6869.443 | 2932.652 | -57.669 | 3.606 | 16.136 | 9/0 |
| roots512 | wall_ns | 6716.283 | 2737.609 | -58.705 | 3.870 | 16.048 | 9/0 |
| chain2 | cpu_ns | 27.819 | 16.844 | -41.844 | 10.860 | 71.034 | 9/0 |
| chain2 | wall_ns | 26.423 | 15.583 | -42.268 | 11.593 | 15.555 | 9/0 |
| chain4 | cpu_ns | 57.266 | 29.405 | -48.114 | 8.384 | 31.680 | 9/0 |
| chain4 | wall_ns | 54.961 | 27.231 | -48.966 | 7.685 | 31.437 | 9/0 |
| chain8 | cpu_ns | 138.270 | 56.945 | -58.009 | 10.427 | 81.473 | 9/0 |
| chain8 | wall_ns | 133.641 | 52.492 | -63.523 | 11.932 | 83.427 | 9/0 |
| chain16 | cpu_ns | 296.639 | 131.712 | -56.772 | 4.951 | 156.674 | 9/0 |
| chain16 | wall_ns | 281.072 | 116.560 | -58.314 | 7.722 | 158.156 | 9/0 |
| chain32 | cpu_ns | 910.076 | 364.114 | -60.191 | 4.504 | 10.848 | 9/0 |
| chain32 | wall_ns | 885.474 | 338.170 | -61.634 | 4.982 | 10.959 | 9/0 |
| chain100 | cpu_ns | 6837.633 | 1480.859 | -78.751 | 5.483 | 17.872 | 9/0 |
| chain100 | wall_ns | 6634.730 | 1317.465 | -80.392 | 5.635 | 19.709 | 9/0 |
| star1 | cpu_ns | 29.215 | 17.115 | -39.953 | 7.091 | 56.975 | 8/1 |
| star1 | wall_ns | 27.825 | 15.462 | -42.301 | 7.360 | 58.148 | 8/1 |
| star2 | cpu_ns | 41.708 | 28.303 | -33.838 | 14.739 | 66.072 | 8/0 |
| star2 | wall_ns | 39.049 | 26.393 | -33.104 | 11.891 | 33.285 | 8/0 |
| star8 | cpu_ns | 127.361 | 79.458 | -37.606 | 5.344 | 16.606 | 9/0 |
| star8 | wall_ns | 123.873 | 75.535 | -38.050 | 5.101 | 16.140 | 9/0 |
| star64 | cpu_ns | 933.044 | 575.197 | -37.618 | 4.953 | 23.551 | 9/0 |
| star64 | wall_ns | 907.552 | 545.513 | -39.014 | 5.145 | 23.560 | 9/0 |
| branch-reentry | cpu_ns | 318.547 | 175.639 | -42.422 | 6.992 | 23.010 | 9/0 |
| branch-reentry | wall_ns | 304.034 | 159.154 | -45.628 | 6.774 | 22.830 | 9/0 |
| identical-sibling-roots | cpu_ns | 25.871 | 16.803 | -38.983 | 8.801 | 75.637 | 7/2 |
| identical-sibling-roots | wall_ns | 24.306 | 15.657 | -39.176 | 8.879 | 77.016 | 7/2 |
| forest8x32 | cpu_ns | 8420.988 | 3080.758 | -64.382 | 6.755 | 19.665 | 9/0 |
| forest8x32 | wall_ns | 8164.660 | 2788.180 | -66.497 | 7.349 | 19.267 | 9/0 |
| forest100x32 | cpu_ns | 157088.516 | 39107.375 | -75.314 | 5.258 | 78.120 | 9/0 |
| forest100x32 | wall_ns | 155292.719 | 38111.563 | -75.865 | 4.966 | 78.600 | 9/0 |
| balanced-binary6 | cpu_ns | 1075.599 | 687.019 | -40.465 | 13.271 | 71.000 | 9/0 |
| balanced-binary6 | wall_ns | 1039.203 | 649.854 | -42.061 | 13.341 | 74.758 | 9/0 |
| special-bits | cpu_ns | 40.485 | 29.529 | -28.935 | 11.717 | 19.843 | 8/1 |
| special-bits | wall_ns | 38.779 | 26.856 | -30.703 | 10.968 | 20.401 | 8/1 |
| root-one-flags16 | cpu_ns | 22.455 | 19.456 | -15.855 | 9.536 | 28.209 | 7/0 |
| root-one-flags16 | wall_ns | 21.267 | 18.289 | -16.956 | 12.816 | 28.576 | 7/0 |
| roots512-flags256 | cpu_ns | 9798.789 | 5827.984 | -42.033 | 4.145 | 32.026 | 9/0 |
| roots512-flags256 | wall_ns | 9469.223 | 5442.680 | -43.009 | 4.379 | 33.732 | 9/0 |
| chain32-flags256 | cpu_ns | 1093.173 | 437.025 | -59.864 | 8.858 | 19.054 | 9/0 |
| chain32-flags256 | wall_ns | 1030.743 | 403.042 | -61.169 | 8.952 | 19.863 | 9/0 |
| branch-reentry-flags1024 | cpu_ns | 563.459 | 415.003 | -41.176 | 6.406 | 131.644 | 9/0 |
| branch-reentry-flags1024 | wall_ns | 520.933 | 376.101 | -41.854 | 6.770 | 136.175 | 9/0 |
| chain100-flags16 | cpu_ns | 7629.232 | 1483.953 | -80.908 | 6.013 | 78.783 | 9/0 |
| chain100-flags16 | wall_ns | 7427.953 | 1351.656 | -82.293 | 5.608 | 79.948 | 9/0 |
| roots-then-chain32 | cpu_ns | 1137.186 | 462.092 | -62.007 | 8.089 | 61.485 | 9/0 |
| roots-then-chain32 | wall_ns | 1096.859 | 420.678 | -63.463 | 10.055 | 62.869 | 9/0 |

## counting-cold
Each array is [peak extra above premeasurement base, retained output capacity bytes, allocator requests, requested bytes, capacity in Clip/range/flag elements, base capacity]. Both arms release all output to preparation baseline after drop. Warm old stack spill only at depth >8; candidate no warm allocations.
| Case | A | B |
|---|---|---|
| flat | [0,0,0,0,[0,0,0],[0,0,0]] | [0,0,0,0,[0,0,0],[0,0,0]] |
| root-one | [224,224,2,224,[4,4,0],[0,0,0]] | [224,224,2,224,[4,4,0],[0,0,0]] |
| root-two | [224,224,2,224,[4,4,0],[0,0,0]] | [224,224,2,224,[4,4,0],[0,0,0]] |
| roots8 | [448,448,4,672,[8,8,0],[0,0,0]] | [448,448,4,672,[8,8,0],[0,0,0]] |
| roots64 | [3584,3584,10,6944,[64,64,0],[0,0,0]] | [3584,3584,10,6944,[64,64,0],[0,0,0]] |
| roots512 | [28672,28672,16,57120,[512,512,0],[0,0,0]] | [28672,28672,16,57120,[512,512,0],[0,0,0]] |
| chain2 | [224,224,2,224,[4,4,0],[0,0,0]] | [224,224,2,224,[4,4,0],[0,0,0]] |
| chain4 | [800,800,4,1376,[16,4,0],[0,0,0]] | [224,224,2,224,[4,4,0],[0,0,0]] |
| chain8 | [3136,3136,7,6048,[64,8,0],[0,0,0]] | [448,448,4,672,[8,8,0],[0,0,0]] |
| chain16 | [13184,12416,11,25376,[256,16,0],[0,0,0]] | [896,896,6,1568,[16,16,0],[0,0,0]] |
| chain32 | [50944,49408,15,100896,[1024,32,0],[0,0,0]] | [1792,1792,8,3360,[32,32,0],[0,0,0]] |
| chain100 | [400384,394240,22,799776,[8192,128,0],[0,0,0]] | [7168,7168,12,14112,[128,128,0],[0,0,0]] |
| star1 | [224,224,2,224,[4,4,0],[0,0,0]] | [224,224,2,224,[4,4,0],[0,0,0]] |
| star2 | [416,416,3,608,[8,4,0],[0,0,0]] | [224,224,2,224,[4,4,0],[0,0,0]] |
| star8 | [1664,1664,7,3104,[32,16,0],[0,0,0]] | [896,896,6,1568,[16,16,0],[0,0,0]] |
| star64 | [13312,13312,13,26400,[256,128,0],[0,0,0]] | [7168,7168,12,14112,[128,128,0],[0,0,0]] |
| branch-reentry | [7168,6400,11,13344,[128,32,0],[0,0,0]] | [1792,1792,8,3360,[32,32,0],[0,0,0]] |
| identical-sibling-roots | [224,224,2,224,[4,4,0],[0,0,0]] | [224,224,2,224,[4,4,0],[0,0,0]] |
| forest8x32 | [396800,395264,21,792608,[8192,256,0],[0,0,0]] | [14336,14336,14,28448,[256,256,0],[0,0,0]] |
| forest100x32 | [3180032,3178496,28,6359072,[65536,4096,0],[0,0,0]] | [229376,229376,22,458528,[4096,4096,0],[0,0,0]] |
| balanced-binary6 | [25088,25088,13,49952,[512,64,0],[0,0,0]] | [12800,12800,12,25376,[256,64,0],[0,0,0]] |
| special-bits | [416,416,3,608,[8,4,0],[0,0,0]] | [224,224,2,224,[4,4,0],[0,0,0]] |
| root-one-flags16 | [256,256,3,256,[4,4,8],[0,0,0]] | [256,256,3,256,[4,4,8],[0,0,0]] |
| roots512-flags256 | [160000,160000,17,188448,[512,512,32832],[0,0,0]] | [160000,160000,17,188448,[512,512,32832],[0,0,0]] |
| chain32-flags256 | [57856,57856,16,109344,[1024,32,2112],[0,0,0]] | [10240,10240,9,11808,[32,32,2112],[0,0,0]] |
| branch-reentry-flags1024 | [28928,28928,12,35872,[128,32,5632],[0,0,0]] | [24320,24320,9,25888,[32,32,5632],[0,0,0]] |
| chain100-flags16 | [400384,395856,23,801392,[8192,128,404],[0,0,0]] | [8784,8784,13,15728,[128,128,404],[0,0,0]] |
| roots-then-chain32 | [51200,49664,16,101408,[1024,64,0],[0,0,0]] | [3584,3584,10,6944,[64,64,0],[0,0,0]] |

## counting-warm
Each array is [peak extra above premeasurement base, retained output capacity bytes, allocator requests, requested bytes, capacity in Clip/range/flag elements, base capacity]. Both arms release all output to preparation baseline after drop. Warm old stack spill only at depth >8; candidate no warm allocations.
| Case | A | B |
|---|---|---|
| flat | [0,0,0,0,[0,0,0],[0,0,0]] | [0,0,0,0,[0,0,0],[0,0,0]] |
| root-one | [0,224,0,0,[4,4,0],[4,4,0]] | [0,224,0,0,[4,4,0],[4,4,0]] |
| root-two | [0,224,0,0,[4,4,0],[4,4,0]] | [0,224,0,0,[4,4,0],[4,4,0]] |
| roots8 | [0,448,0,0,[8,8,0],[8,8,0]] | [0,448,0,0,[8,8,0],[8,8,0]] |
| roots64 | [0,3584,0,0,[64,64,0],[64,64,0]] | [0,3584,0,0,[64,64,0],[64,64,0]] |
| roots512 | [0,28672,0,0,[512,512,0],[512,512,0]] | [0,28672,0,0,[512,512,0],[512,512,0]] |
| chain2 | [0,224,0,0,[4,4,0],[4,4,0]] | [0,224,0,0,[4,4,0],[4,4,0]] |
| chain4 | [0,800,0,0,[16,4,0],[16,4,0]] | [0,224,0,0,[4,4,0],[4,4,0]] |
| chain8 | [0,3136,0,0,[64,8,0],[64,8,0]] | [0,448,0,0,[8,8,0],[8,8,0]] |
| chain16 | [768,12416,1,768,[256,16,0],[256,16,0]] | [0,896,0,0,[16,16,0],[16,16,0]] |
| chain32 | [1536,49408,2,2304,[1024,32,0],[1024,32,0]] | [0,1792,0,0,[32,32,0],[32,32,0]] |
| chain100 | [6144,394240,4,11520,[8192,128,0],[8192,128,0]] | [0,7168,0,0,[128,128,0],[128,128,0]] |
| star1 | [0,224,0,0,[4,4,0],[4,4,0]] | [0,224,0,0,[4,4,0],[4,4,0]] |
| star2 | [0,416,0,0,[8,4,0],[8,4,0]] | [0,224,0,0,[4,4,0],[4,4,0]] |
| star8 | [0,1664,0,0,[32,16,0],[32,16,0]] | [0,896,0,0,[16,16,0],[16,16,0]] |
| star64 | [0,13312,0,0,[256,128,0],[256,128,0]] | [0,7168,0,0,[128,128,0],[128,128,0]] |
| branch-reentry | [768,6400,1,768,[128,32,0],[128,32,0]] | [0,1792,0,0,[32,32,0],[32,32,0]] |
| identical-sibling-roots | [0,224,0,0,[4,4,0],[4,4,0]] | [0,224,0,0,[4,4,0],[4,4,0]] |
| forest8x32 | [1536,395264,2,2304,[8192,256,0],[8192,256,0]] | [0,14336,0,0,[256,256,0],[256,256,0]] |
| forest100x32 | [1536,3178496,2,2304,[65536,4096,0],[65536,4096,0]] | [0,229376,0,0,[4096,4096,0],[4096,4096,0]] |
| balanced-binary6 | [0,25088,0,0,[512,64,0],[512,64,0]] | [0,12800,0,0,[256,64,0],[256,64,0]] |
| special-bits | [0,416,0,0,[8,4,0],[8,4,0]] | [0,224,0,0,[4,4,0],[4,4,0]] |
| root-one-flags16 | [0,256,0,0,[4,4,8],[4,4,8]] | [0,256,0,0,[4,4,8],[4,4,8]] |
| roots512-flags256 | [0,160000,0,0,[512,512,32832],[512,512,32832]] | [0,160000,0,0,[512,512,32832],[512,512,32832]] |
| chain32-flags256 | [1536,57856,2,2304,[1024,32,2112],[1024,32,2112]] | [0,10240,0,0,[32,32,2112],[32,32,2112]] |
| branch-reentry-flags1024 | [768,28928,1,768,[128,32,5632],[128,32,5632]] | [0,24320,0,0,[32,32,5632],[32,32,5632]] |
| chain100-flags16 | [6144,395856,4,11520,[8192,128,404],[8192,128,404]] | [0,8784,0,0,[128,128,404],[128,128,404]] |
| roots-then-chain32 | [1536,49664,2,2304,[1024,64,0],[1024,64,0]] | [0,3584,0,0,[64,64,0],[64,64,0]] |

## Evidence identities
Raw timing-cold 800996B dc352da47751e5aad893d612d76c804653bfddeeb2189b0202a27fb9f00349bc; complete fa188b2eaf728b2563d4fbef7430fc9636879265e15b78294f728a71e44a9d71.
Raw timing-warm 798976B 5def8f5da8014e5085dc18f2341e1af457047d022d0855378c9259eb22c2a0e8; complete a119ff47ea7ce18990b312b0492029925107f4d9a6ad56cfc8ef49d5404ab413.
Raw counting-cold 221394B 3a403d050fe9571bf431822b8708c996df24b1963d9f4fcb15ae66903534467f; complete 87d42babc2f973cec62495f45600536f0ec5b5703107b50137701a774fb33b6c.
Raw counting-warm 218470B 9d6942a69760d32dedf357a835274712a63ff4dd8ee1bff5a174a0e34de6c460; complete 462de6838d5b660ab292e8f62d8b8d825edb7c63218762c021179889dbf8a5a6.
Runner 17494B 4570309295a51f63d4abae8a3879dd6efd94064e7b09524c1b67e94cc06a7f9c; actual manifest 8605B 7fc8eade63de251fb30e242e62a017beced79eb4d4a05eeb6e94b7d9355a5b78.
Next conditional native gate actual pinned Linux root WgpuHeadlessRenderer, exact pixel equivalence with nonblank sentinels, depths 1/32/100, siblings/re-entry/identical/scroll, ordinary zero-mask and flag-alignment controls. Preserve separate path-hull candidate state. Real hardware/FPS remain unproved.
## Source and proof provenance
Exact source identities (bytes, SHA256, Git blob; before / after):
- vendor/gpui-fast-wgpu/src/fast/rounded_clip.rs: 25686 fa17932200644f9445555ee56a0c5734d636c2a31607c6156663861018adc4bb 471c25bb3663b1a097bb68157720c13cfe9d6d3c / 27257 eadee19054349e9e22324a942421063131e0299329be4c1f1fbe886044907957 4e673659eb2232f0c3526141ec5b6fa267668251.
- vendor/gpui-fast-wgpu/src/fast/frame.rs: 38742 e34969c14e5a1076739ba110421ffb31c5d980bd72bfbc3a01e2ca959e5ae602 c2f1fccfc1a1161ce35b7515de79f921051c16fc / 38535 4e071c5cf9d1afd43aa2aae8afa5f01169f0863fccb7e8ed18fb709060a198e9 5616b286d8e7e004d57ef5bd1668bd077853b610.
- Actual System A 4568536B ef010aac81a43d017e50950f7a63f29cb792f39f2e7737e277f9910dc9dd0ee3; System B 4565272B 279af54da8575d9d35d4c33af77529ab8adbc75503132b9ad896875be8dfb58f.
- Counting A 4553584B 3077fbbc9ff4ea0a521bb2fb96728ff3e57fd3a175ce62f45c50d5ba31e4224c; Counting B 4550208B 9bd7ea508acce6ed2afe7c7db947e18413c67aac8ed748aaa4e9f4c7cf7c0702.
- SmallVec rlib 299320B f694c12dd10f729bbabb8086f0d90303efd2f5f5800471d532a60175aaf694c4.
- Exact static list 842B ea76bc019da36bf0c75fabbfdc68e017a3e9a66aeadc0abd4cd45861d1d5a658. Parity A1881B 5ef9915048904459b622f0bbb3b1684c8892191c3931a37908fd2694c3213566, B1871B eb8675986a9484ad847043ece004f88822432ab66fd207a60273eca8abc819c0; all four actual outputs byte-identical with corresponding static predictions. Each test independent whole ancestor stack oracle checks ordered referenced clip words including special bit patterns, overlapping immutable ranges, binding order, flag rows and alignment; no raw native pixel identity. Values below are logical output lengths (not capacity), same flags and binding count both arms.
| Case | A clips | B clips | bindings | flags | semantic | raw witness A/B |
|---|---:|---:|---:|---:|---|---|
| flat | 0 | 0 | 0 | 0 | cbf29ce484222325 | 0000000000000000 / 0000000000000000 |
| root-one | 1 | 1 | 1 | 0 | 353dad9eb68fe61a | 0a0ffd2000000000 / 0a0ffd2000000000 |
| root-two | 2 | 2 | 2 | 0 | d05c739c1cf167a0 | 0ee0401c00007530 / 0ee0401c00007530 |
| roots8 | 8 | 8 | 8 | 0 | 40ddcdd2b60936ad | 139c43fd00011170 / 139c43fd00011170 |
| roots64 | 64 | 64 | 64 | 0 | b6c83356bbd346e5 | 1773cc84d8017124 / 1773cc84d8017124 |
| roots512 | 512 | 512 | 512 | 0 | 245e7594224f7525 | 200186ff4001ff00 / 200186ff4001ff00 |
| chain2 | 3 | 2 | 2 | 0 | 9c87857a966f6e19 | 0edf1b2400007530 / 0edee08c00000000 |
| chain4 | 10 | 4 | 4 | 0 | 2db494e93a449421 | 13af8ef40001d4c0 / 13b1159400000000 |
| chain8 | 36 | 8 | 8 | 0 | 4ce81823f3a45ecd | 0fb3052400036b00 / 0fb14fa400000000 |
| chain16 | 136 | 16 | 16 | 0 | 48ea9dde5297a675 | 0fad1de900075300 / 0fa9746900000000 |
| chain32 | 528 | 32 | 32 | 0 | 099f599b8e4be6c5 | 0bc1cb89b00b5a40 / 0bbc1e69b0000000 |
| chain100 | 5050 | 100 | 100 | 0 | 1cde3bd5de490381 | 06493c8d00135600 / 0640d38d00000000 |
| star1 | 3 | 2 | 2 | 0 | 9c87857a966f6e19 | 0edf1b2400007530 / 0edee08c00000000 |
| star2 | 5 | 4 | 3 | 0 | afa64cbe65bf3619 | 0ecd40d40000ea60 / 0ecd19c400009c40 |
| star8 | 17 | 16 | 9 | 0 | de0db10bd2fcd4aa | 160dd540800249f0 / 160dc1b8800222e0 |
| star64 | 129 | 128 | 65 | 0 | ec4b638eaf1ba45a | 17d250f7dc02e824 / 17d24e09dc02e248 |
| branch-reentry | 78 | 25 | 21 | 0 | 3323076d33979363 | 0cd7a4815002dc6c / 0cd697f35000d6d8 |
| identical-sibling-roots | 2 | 2 | 2 | 0 | d273dc5751c167a0 | 0edf387000007530 / 0edf387000007530 |
| forest8x32 | 4224 | 256 | 256 | 0 | 94772bbf82b9d525 | 08047436d0083000 / 08001436d0007000 |
| forest100x32 | 52800 | 3200 | 3200 | 0 | c3d03cca1df54625 | 190cf186cb59c400 / 1900dd86cb418c00 |
| balanced-binary6 | 321 | 192 | 63 | 0 | 75175583fe1d1e25 | 0f620c84a804ce78 / 0f64f890a802d690 |
| special-bits | 5 | 4 | 3 | 0 | a3d08fcb3b10822d | 0ef3d1eb1c3dea60 / 0ef3f8fb1c3d9c40 |
| root-one-flags16 | 1 | 1 | 1 | 8 | 353dad9eb68fe61a | 17fbcd4c00000000 / 17fbcd4c00000000 |
| roots512-flags256 | 512 | 512 | 512 | 32832 | 245e7594224f7525 | 0184fe4001ff0000 / 0184fe4001ff0000 |
| chain32-flags256 | 528 | 32 | 32 | 2112 | 099f599b8e4be6c5 | ad0e70100f230000 / a57cf01000000000 |
| branch-reentry-flags1024 | 78 | 25 | 21 | 5632 | 3323076d33979363 | 461ee9c00249f000 / 454811c000abe000 |
| chain100-flags16 | 5050 | 100 | 100 | 404 | 1cde3bd5de490381 | 927916a026ac0000 / 81a716a000000000 |
| roots-then-chain32 | 544 | 48 | 48 | 0 | 61a03fce0a1f9295 | 0bbe416f49084918 / 0bba3a2f4900b798 |

Implementation: reuse a parent [count,start] only if immutable parent range ends at current clip table tail, append one unchanged clip; otherwise extend from exact prior range and append one clip. Range/texel overflow guarded; previous rows immutable; no changes to shader traversal, clip binding order, zero unmasked row or aligned flags. Existing test-only old push preserved. Actual native Mask.prepare may skip unchanged flag upload; these flags cases measure forced packing, not stable native cache hit. No product acceptance: ordinary flat shows 7/9 losses cold, not all nine; under frozen all-nine decision gate phase GO for native check only, not permission to disregard directional costs. Native test should compare exact RGBA of real root renderer, nonblank interior/exterior sentinels; existing depth100 scene and actual declarative depth32/node5000 bound, no inferred frequency.