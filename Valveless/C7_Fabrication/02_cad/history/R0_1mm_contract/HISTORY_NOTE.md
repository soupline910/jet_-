# Historical 1 mm candidate

These are preserved source bindings and expectation fixtures for the root's old
`C7-VL-MC-S1-R0` master, SHA256
`5adbf2ca6ae907b9981a5b7ec6bb808f1223be3f0bb75e996c4f7e158dfb1447`.
They are byte snapshots for review, not a test suite to execute in this nested
directory. The full root snapshot in
`../../../07_release/history/C7_R0_before_mass_priority_change.zip` preserves the
original directory layout for reproduction in a separate workspace.

Current code and deliverables use the 1.5 mm `C7-VL-MC-S15-R1` master. Root's
historical job `CAD_TESTS_ADAPTIVE_R1` names the code correction and still used
the old master; its receipt makes that distinction explicit. The earlier
non-adaptive-volume failure and original diagnostic source/report remain under
`../../failed_attempts/geometry_R0`.
