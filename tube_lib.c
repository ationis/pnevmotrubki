#include <windows.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>

#define LIB_ID 1000
#define BAR_1 2001
#define COMPACT_BAR1 2000

static HMODULE g_hmod = NULL;

BOOL WINAPI DllMain(HINSTANCE hinst, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) g_hmod = hinst;
    return TRUE;
}

/* Каталог, где лежит сама DLL (с обратным слэшем на конце). */
static int dll_dir(char *path) {
    DWORD n = GetModuleFileNameA(g_hmod, path, MAX_PATH);
    if (n == 0) return 0;
    char *slash = strrchr(path, '\\');
    if (!slash) return 0;
    slash[1] = 0;
    return 1;
}

static void logline(const char *fmt, ...) {
    char path[MAX_PATH];
    char line[1024];
    va_list ap;
    if (!dll_dir(path)) return;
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
    if (!dll_dir(dir)) return;
    logline("LIBRARYENTRY Comm=%u dir=%s", Comm, dir);

    char target[MAX_PATH];
    if (Comm == 1) {
        /* «Построить трубку» — открыть панель, там диаметр/цвет и кнопка. */
        wsprintfA(target, "%s\\Пневмотрубки.exe", dir);
        if (GetFileAttributesA(target) == INVALID_FILE_ATTRIBUTES) {
            wsprintfA(target, "%s\\panel.bat", dir);
            ShellExecuteA(NULL, "open", target, NULL, dir, SW_SHOWNORMAL);
        } else {
            ShellExecuteA(NULL, "open", target, NULL, dir, SW_SHOWNORMAL);
        }
    } else {
        /* «Быстрая сборка» — --auto без интерфейса, с последними настройками. */
        STARTUPINFOA si = {0};
        PROCESS_INFORMATION pi = {0};
        char cmd[MAX_PATH * 2];
        si.cb = sizeof(si);
        wsprintfA(cmd, "python.exe \"%s\\build_tube.py\" --auto", dir);
        if (!CreateProcessA(NULL, cmd, NULL, NULL, FALSE, CREATE_NEW_CONSOLE,
                            NULL, dir, &si, &pi)) {
            logline("CreateProcess failed err=%lu", GetLastError());
        } else {
            CloseHandle(pi.hProcess);
            CloseHandle(pi.hThread);
        }
    }
}
