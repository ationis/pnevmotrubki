#include <windows.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>

#define LIB_ID 1000
#define BAR_1 2001
#define COMPACT_BAR1 2000

static void logline(const char *fmt, ...) {
    char path[MAX_PATH];
    char line[1024];
    va_list ap;
    DWORD n = GetModuleFileNameA(NULL, path, MAX_PATH);
    if (n == 0) return;
    char *slash = strrchr(path, '\\');
    if (slash) slash[1] = 0;
    strcat_s(path, MAX_PATH, "tube_lib.log");
    va_start(ap, fmt);
    vsnprintf(line, sizeof(line), fmt, ap);
    va_end(ap);
    FILE *f = fopen(path, "ab");
    if (f) { fprintf(f, "%s\n", line); fclose(f); }
}

__declspec(dllexport) int WINAPI LIBRARYID(void) { return LIB_ID; }

__declspec(dllexport) const char *WINAPI LIBRARYNAME(void) {
    return "\xcf\xed\xe5\xe2\xec\xee\xf2\xf0\xf3\xe1\xea\xe8"; /* Пневмотрубки, cp1251 */
}

__declspec(dllexport) int WINAPI LibToolBarId(int barType, int index) {
    logline("LibToolBarId barType=%d index=%d", barType, index);
    if (barType == 0) return index == 0 ? COMPACT_BAR1 : -1;
    return index == 0 ? BAR_1 : -1;
}

__declspec(dllexport) void WINAPI LIBRARYENTRY(UINT Comm) {
    char dir[MAX_PATH];
    DWORD n = GetModuleFileNameA(NULL, dir, MAX_PATH);
    logline("LIBRARYENTRY Comm=%u module=%s", Comm, n ? dir : "?");
    if (!n) return;
    char *slash = strrchr(dir, '\\');
    if (!slash) return;
    *slash = 0;

    char target[MAX_PATH];
    if (Comm == 2) {
        wsprintfA(target, "%s\\Пневмотрубки.exe", dir);
        SHELLEXECUTEINFOA sei = {0};
        sei.cbSize = sizeof(sei);
        sei.fMask = SEE_MASK_NOCLOSEPROCESS;
        sei.lpVerb = "open";
        sei.lpFile = target;
        sei.lpDirectory = dir;
        sei.nShow = SW_SHOWNORMAL;
        if (!ShellExecuteExA(&sei)) {
            wsprintfA(target, "%s\\panel.bat", dir);
            ShellExecuteA(NULL, "open", target, NULL, dir, SW_SHOWNORMAL);
        }
    } else {
        wsprintfA(target, "python \"%s\\build_tube.py\" --auto", dir);
        ShellExecuteA(NULL, "open", "cmd.exe", target, dir, SW_SHOWNORMAL);
    }
}
