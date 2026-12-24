#include <windows.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>

#define LIB_ID 1000
#define BAR_1 2001
#define COMPACT_BAR1 2000
#define EXE_RES 3000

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

/* Достаёт панель из ресурса DLL в %LOCALAPPDATA%\Pnevmotrubki\Пневмотрубки.exe.
   Возвращает 1 при успехе и путь в out. */
static int extract_panel(char *out, int cap) {
    (void)cap;
    const char *local = getenv("LOCALAPPDATA");
    if (!local || !*local) return 0;

    char dir[MAX_PATH];
    wsprintfA(dir, "%s\\Pnevmotrubki", local);
    CreateDirectoryA(dir, NULL);

    HRSRC hr = FindResourceA(g_hmod, MAKEINTRESOURCEA(EXE_RES), RT_RCDATA);
    if (!hr) { logline("extract: нет ресурса %d", EXE_RES); return 0; }
    DWORD size = SizeofResource(g_hmod, hr);
    HGLOBAL hg = LoadResource(g_hmod, hr);
    void *payload = hg ? LockResource(hg) : NULL;
    if (!payload || !size) { logline("extract: ресурс пуст"); return 0; }

    wsprintfA(out, "%s\\Пневмотрубки.exe", dir);

    WIN32_FILE_ATTRIBUTE_DATA fa;
    if (GetFileAttributesExA(out, GetFileExInfoStandard, &fa) &&
        fa.nFileSizeHigh == 0 && fa.nFileSizeLow == size) {
        return 1; /* уже распаковано */
    }

    HANDLE f = CreateFileA(out, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS,
                           FILE_ATTRIBUTE_NORMAL, NULL);
    if (f == INVALID_HANDLE_VALUE) {
        logline("extract: CreateFile err=%lu", GetLastError());
        return 0;
    }
    DWORD written = 0;
    BOOL ok = WriteFile(f, payload, size, &written, NULL);
    CloseHandle(f);
    if (!ok || written != size) { logline("extract: запись не удалась"); return 0; }
    logline("extract: %s (%lu байт)", out, size);
    return 1;
}

__declspec(dllexport) void WINAPI LIBRARYENTRY(UINT Comm) {
    char dir[MAX_PATH];
    if (!dll_dir(dir)) return;
    logline("LIBRARYENTRY Comm=%u dir=%s", Comm, dir);

    char target[MAX_PATH];
    /* Единственная команда: открыть панель «Пневмотрубки».
       Панель лежит ресурсом внутри DLL и распаковывается в %LOCALAPPDATA%. */
    if (!extract_panel(target, sizeof(target))) {
        /* запасной вариант: панель рядом с DLL */
        wsprintfA(target, "%s\\Пневмотрубки.exe", dir);
        if (GetFileAttributesA(target) == INVALID_FILE_ATTRIBUTES) {
            wsprintfA(target, "%s\\panel.bat", dir);
        }
    }
    ShellExecuteA(NULL, "open", target, NULL, dir, SW_SHOWNORMAL);
}
