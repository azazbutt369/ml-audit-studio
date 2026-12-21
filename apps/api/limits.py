"""Per-worker limits before importing parsers or reading any client bytes."""

import sys


def enforce():
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (35, 36))
        resource.setrlimit(resource.RLIMIT_AS, (3072 * 1024**2,) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    elif sys.platform == "win32":
        windows_job()
    else:
        raise RuntimeError("Use Linux containers or Windows for private ingestion")


def windows_job():
    import ctypes as C
    from ctypes import wintypes as W

    # JOB_OBJECT_LIMIT_PROCESS_TIME, ACTIVE_PROCESS and PROCESS_MEMORY
    class Basic(C.Structure):
        _fields_ = [
            ("process_time", C.c_int64),
            ("job_time", C.c_int64),
            ("flags", W.DWORD),
            ("min_set", C.c_size_t),
            ("max_set", C.c_size_t),
            ("processes", W.DWORD),
            ("affinity", C.c_size_t),
            ("priority", W.DWORD),
            ("scheduling", W.DWORD),
        ]

    class Extended(C.Structure):
        _fields_ = [
            ("basic", Basic),
            ("io", C.c_uint64 * 6),
            ("memory", C.c_size_t),
            ("remaining", C.c_size_t * 3),
        ]

    kernel = C.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [C.c_void_p, W.LPCWSTR]
    kernel.CreateJobObjectW.restype = W.HANDLE
    kernel.GetCurrentProcess.restype = W.HANDLE
    kernel.SetInformationJobObject.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
    # Keep the handle open for the lifetime of this one-shot process.
    job = kernel.CreateJobObjectW(None, None)
    limits = Extended()
    limits.basic.flags = 0x2 | 0x8 | 0x100
    limits.basic.process_time = 35 * 10_000_000
    limits.basic.processes = 1
    limits.memory = 3072 * 1024**2
    if (
        not job
        or not kernel.SetInformationJobObject(job, 9, C.byref(limits), C.sizeof(limits))
        or not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess())
    ):
        raise C.WinError(C.get_last_error())
