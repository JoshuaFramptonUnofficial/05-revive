"""Throwaway loop process for the Frida toolchain self-test: calls kernel32 Sleep/GetTickCount64 forever."""
import ctypes, sys, time
k = ctypes.windll.kernel32
t0 = time.time()
while time.time() - t0 < 120:
    k.Sleep(20)
    k.GetTickCount64()
