# Source Code Problems Fixed

This note accompanies the exercise requirements. It lists only problems found in the original source code and the fixes made to them. It does not list features that were not implemented in the starter code.

## Server startup used the wrong ports and stopped after a delay

The original `main.py` started Greenlee, ENTES, and CIRCUTOR on ports `5001`, `5002`, and `5003`, which did not match the documented ports. It then slept for five seconds and exited, stopping the daemon servers. The example requests were commented out and used incomplete commands.

**Fix:** The servers now use the configured ports and commands, and the main process stays active until interrupted or a server reports a socket failure. The test runner sends the complete command for each selected ammeter.

## The server assumed one `recv` contained a complete command

The original server compared one `recv(1024)` result with the full command. TCP can split a command across reads, so a valid request could be rejected. The server also had no read timeout, did not report unknown commands, and let measurement exceptions interrupt request handling.

**Fix:** The client sends a newline-terminated command. The server reads until the newline or a timeout, returns clear errors for incomplete or unknown commands, and catches measurement failures. `SO_REUSEADDR` was added to make server restarts easier.

## The example runner could not call the framework

The starter framework used `Dict` in its return annotation without importing it. The example runner also called `run_test()` without the required meter argument.

**Fix:** The completed interface uses the built-in `dict` annotation, and the runner passes the selected meter name along with its sampling settings. The new sampling, analysis, and reporting behavior is described in [IMPLEMENTED_FEATURES.md](IMPLEMENTED_FEATURES.md).

## The client printed responses instead of returning them

The original client printed the response and did not return it to the test framework. It also labeled every response as amperes, including CIRCUTOR's result, whose formula produces volt-seconds.

**Fix:** The client now returns the server response for the framework to process. Responses include the configured unit; CIRCUTOR is labeled `V·s`.

## Each emulator reset the shared random generator

The original base class called `random.seed(time.time())` every time an emulator was created. Starting another emulator reset the shared sequence, making readings harder to reproduce.

**Fix:** The per-instance reseeding was removed. `main.py` seeds once at startup using the value in `config/config.json`.

## The logger did not write to its intended file

The original logger created a log directory and filename but never attached a file handler, so its messages were not saved. The test framework did not use it.

**Fix:** The logger now writes a text log for each run, and the test framework records the run settings, each attempt and result, and the final status.
