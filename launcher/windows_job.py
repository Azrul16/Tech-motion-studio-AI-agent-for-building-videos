"""Windows-owned process tree: every child dies when the owner closes its handle."""
import ctypes
from ctypes import wintypes as W
import os
import subprocess

if os.name != 'nt':
    raise RuntimeError('The desktop launcher requires Windows')

kernel = ctypes.WinDLL('kernel32', use_last_error=True)
SIZE_T = ctypes.c_size_t


class BASIC_LIMITS(ctypes.Structure):
    _fields_ = [('PerProcessUserTimeLimit', ctypes.c_longlong),
                ('PerJobUserTimeLimit', ctypes.c_longlong), ('LimitFlags', W.DWORD),
                ('MinimumWorkingSetSize', SIZE_T), ('MaximumWorkingSetSize', SIZE_T),
                ('ActiveProcessLimit', W.DWORD), ('Affinity', SIZE_T),
                ('PriorityClass', W.DWORD), ('SchedulingClass', W.DWORD)]


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in (
        'ReadOperationCount', 'WriteOperationCount', 'OtherOperationCount',
        'ReadTransferCount', 'WriteTransferCount', 'OtherTransferCount')]


class EXTENDED_LIMITS(ctypes.Structure):
    _fields_ = [('BasicLimitInformation', BASIC_LIMITS), ('IoInfo', IO_COUNTERS),
                ('ProcessMemoryLimit', SIZE_T), ('JobMemoryLimit', SIZE_T),
                ('PeakProcessMemoryUsed', SIZE_T), ('PeakJobMemoryUsed', SIZE_T)]


class STARTUPINFO(ctypes.Structure):
    _fields_ = [('cb', W.DWORD), ('lpReserved', W.LPWSTR), ('lpDesktop', W.LPWSTR),
                ('lpTitle', W.LPWSTR), *[(name, W.DWORD) for name in (
                    'dwX', 'dwY', 'dwXSize', 'dwYSize', 'dwXCountChars',
                    'dwYCountChars', 'dwFillAttribute', 'dwFlags')],
                ('wShowWindow', W.WORD), ('cbReserved2', W.WORD),
                ('lpReserved2', ctypes.POINTER(W.BYTE)), ('hStdInput', W.HANDLE),
                ('hStdOutput', W.HANDLE), ('hStdError', W.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', W.HANDLE), ('hThread', W.HANDLE),
                ('dwProcessId', W.DWORD), ('dwThreadId', W.DWORD)]


kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, W.LPCWSTR]
kernel.CreateJobObjectW.restype = W.HANDLE
kernel.SetInformationJobObject.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD]
kernel.SetInformationJobObject.restype = W.BOOL
kernel.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
kernel.AssignProcessToJobObject.restype = W.BOOL
kernel.CloseHandle.argtypes = [W.HANDLE]
kernel.CloseHandle.restype = W.BOOL
kernel.CreateProcessW.argtypes = [W.LPCWSTR, W.LPWSTR, ctypes.c_void_p, ctypes.c_void_p,
                                 W.BOOL, W.DWORD, ctypes.c_void_p, W.LPCWSTR,
                                 ctypes.POINTER(STARTUPINFO), ctypes.POINTER(PROCESS_INFORMATION)]
kernel.CreateProcessW.restype = W.BOOL
kernel.ResumeThread.argtypes = [W.HANDLE]
kernel.ResumeThread.restype = W.DWORD
kernel.GetExitCodeProcess.argtypes = [W.HANDLE, ctypes.POINTER(W.DWORD)]
kernel.GetExitCodeProcess.restype = W.BOOL
kernel.TerminateProcess.argtypes = [W.HANDLE, W.UINT]
kernel.TerminateProcess.restype = W.BOOL
kernel.GetCurrentProcess.argtypes = []
kernel.GetCurrentProcess.restype = W.HANDLE
kernel.GetProcessTimes.argtypes = [W.HANDLE, *[ctypes.POINTER(W.FILETIME)] * 4]
kernel.GetProcessTimes.restype = W.BOOL
kernel.CreateMutexW.argtypes = [ctypes.c_void_p, W.BOOL, W.LPCWSTR]
kernel.CreateMutexW.restype = W.HANDLE


def check(result):
    if not result:
        raise ctypes.WinError(ctypes.get_last_error())
    return result


def current_process_birth():
    times = [W.FILETIME() for _ in range(4)]
    check(kernel.GetProcessTimes(kernel.GetCurrentProcess(), *(ctypes.byref(t) for t in times)))
    return (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime


class WorkspaceLock:
    def __init__(self, name):
        self.handle = check(kernel.CreateMutexW(None, False, name))
        if ctypes.get_last_error() == 183:
            self.close()
            raise RuntimeError('This V2 workspace is already open. Use its existing command window.')

    def close(self):
        if self.handle:
            kernel.CloseHandle(self.handle)
            self.handle = None


class OwnedProcess:
    def __init__(self, handle, pid):
        self.handle, self.pid = handle, pid

    def poll(self):
        code = W.DWORD()
        check(kernel.GetExitCodeProcess(self.handle, ctypes.byref(code)))
        return None if code.value == 259 else code.value

    def close(self):
        if self.handle:
            kernel.CloseHandle(self.handle)
            self.handle = None


class WindowsJob:
    def __init__(self):
        self.handle = check(kernel.CreateJobObjectW(None, None))
        self.children = []
        limits = EXTENDED_LIMITS()
        limits.BasicLimitInformation.LimitFlags = 0x00002000  # KILL_ON_JOB_CLOSE
        try:
            check(kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
        except BaseException:
            self.close()
            raise

    def spawn(self, args, *, cwd, env):
        """Assign the child while suspended, before it can create any descendants."""
        startup = STARTUPINFO()
        startup.cb = ctypes.sizeof(startup)
        process = PROCESS_INFORMATION()
        command = ctypes.create_unicode_buffer(subprocess.list2cmdline([str(a) for a in args]))
        environment = ctypes.create_unicode_buffer('\0'.join(
            f'{key}={value}' for key, value in sorted(env.items(), key=lambda item: item[0].upper())
        ) + '\0\0')
        flags = 0x00000004 | 0x00000400 | 0x00000200  # suspended, Unicode env, own process group
        check(kernel.CreateProcessW(str(args[0]), command, None, None, True, flags,
                                    environment, str(cwd), ctypes.byref(startup), ctypes.byref(process)))
        try:
            check(kernel.AssignProcessToJobObject(self.handle, process.hProcess))
            if kernel.ResumeThread(process.hThread) == 0xFFFFFFFF:
                raise ctypes.WinError(ctypes.get_last_error())
        except BaseException:
            kernel.TerminateProcess(process.hProcess, 1)
            kernel.CloseHandle(process.hProcess)
            raise
        finally:
            kernel.CloseHandle(process.hThread)
        child = OwnedProcess(process.hProcess, process.dwProcessId)
        self.children.append(child)
        return child

    def close(self):
        if self.handle:
            kernel.CloseHandle(self.handle)
            self.handle = None
        for child in self.children:
            child.close()
        self.children.clear()
