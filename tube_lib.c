#include <windows.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
#include <wchar.h>

#define LIB_ID 1000
#define BAR_1 2001
#define COMPACT_BAR1 2000
#define EXE_RES 3000

static HMODULE g_hmod = NULL;
static wchar_t g_dir[MAX_PATH];   /* папка самой DLL, с обратным слэшем */

static void init_dir(void) {
    if (g_dir[0]) return;
    DWORD n = GetModuleFileNameW(g_hmod, g_dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) { g_dir[0] = 0; return; }
    wchar_t *slash = wcsrchr(g_dir, L'\\');
    if (!slash) { g_dir[0] = 0; return; }
    slash[1] = 0;
}

BOOL WINAPI DllMain(HINSTANCE hinst, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) { g_hmod = hinst; init_dir(); }
    return TRUE;
}

static void logline(const char *fmt, ...) {
    if (!g_dir[0]) return;
    char line[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(line, sizeof(line), fmt, ap);
    va_end(ap);

    wchar_t path[MAX_PATH];
    lstrcpynW(path, g_dir, MAX_PATH);
    lstrcatW(path, L"tube_lib.log");

    int need = WideCharToMultiByte(CP_UTF8, 0, path, -1, NULL, 0, NULL, NULL);
    char apath[MAX_PATH * 3];
    if (need <= 0 || need > (int)sizeof(apath)) return;
    WideCharToMultiByte(CP_UTF8, 0, path, -1, apath, sizeof(apath), NULL, NULL);

    FILE *f = fopen(apath, "ab");
    if (f) { fprintf(f, "%s\n", line); fclose(f); }
}

__declspec(dllexport) int WINAPI LIBRARYID(void) { return LIB_ID; }

__declspec(dllexport) const char *WINAPI LIBRARYNAME(void) {
    return "\xcf\xed\xe5\xe2\xec\xee\xf2\xf0\xf3\xe1\xea\xe8"; /* Пневмотрубки, cp1251 */
}

__declspec(dllexport) int WINAPI LibToolBarId(int barType, int index) {
    if (barType == 0) return index == 0 ? COMPACT_BAR1 : -1;
    return index == 0 ? BAR_1 : -1;
}

/* Старый вариант: панель лежит ресурсом внутри DLL, распаковывается в
   %LOCALAPPDATA%\Pnevmotrubki\Пневмотрубки.exe. Возвращает 1 при успехе. */
static int extract_panel(wchar_t *out, int cap) {
    (void)cap;
    wchar_t dir[MAX_PATH];
    DWORD n = GetEnvironmentVariableW(L"LOCALAPPDATA", dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return 0;
    lstrcatW(dir, L"\\Pnevmotrubki");
    CreateDirectoryW(dir, NULL);

    HRSRC hr = FindResourceW(g_hmod, MAKEINTRESOURCEW(EXE_RES),
                             MAKEINTRESOURCEW(10) /* RT_RCDATA */);
    if (!hr) return 0;
    DWORD size = SizeofResource(g_hmod, hr);
    HGLOBAL hg = LoadResource(g_hmod, hr);
    void *payload = hg ? LockResource(hg) : NULL;
    if (!payload || !size) return 0;

    lstrcpynW(out, dir, MAX_PATH);
    lstrcatW(out, L"\\Пневмотрубки.exe");

    WIN32_FILE_ATTRIBUTE_DATA fa;
    if (GetFileAttributesExW(out, GetFileExInfoStandard, &fa) &&
        fa.nFileSizeHigh == 0 && fa.nFileSizeLow == size) {
        return 1; /* уже распаковано */
    }

    HANDLE f = CreateFileW(out, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS,
                           FILE_ATTRIBUTE_NORMAL, NULL);
    if (f == INVALID_HANDLE_VALUE) {
        logline("extract: CreateFile err=%lu", GetLastError());
        return 0;
    }
    DWORD written = 0;
    BOOL ok = WriteFile(f, payload, size, &written, NULL);
    CloseHandle(f);
    if (!ok || written != size) { logline("extract: запись не удалась"); return 0; }
    logline("extract: %lu байт", size);
    return 1;
}

__declspec(dllexport) void WINAPI LIBRARYENTRY(UINT Comm) {
    init_dir();
    if (!g_dir[0]) return;
    logline("LIBRARYENTRY Comm=%u", Comm);

    wchar_t target[MAX_PATH];

    /* 1) Панель через установленный Python: pythonw.exe <dir>pnevmotrubki_app.py.
       Без .bat — иначе Windows показывает «не удаётся проверить издателя». */
    wchar_t app[MAX_PATH];
    lstrcpynW(app, g_dir, MAX_PATH);
    lstrcatW(app, L"pnevmotrubki_app.py");
    wchar_t pyw[MAX_PATH];
    if (GetFileAttributesW(app) != INVALID_FILE_ATTRIBUTES &&
        SearchPathW(NULL, L"pythonw.exe", NULL, MAX_PATH, pyw, NULL) > 0) {
        wchar_t params[MAX_PATH + 8];
        lstrcpynW(params, L"\"", 3);
        lstrcatW(params, app);
        lstrcatW(params, L"\"");
        logline("запуск панели: pythonw %ls", app);
        ShellExecuteW(NULL, L"open", pyw, params, g_dir, SW_SHOWNORMAL);
        return;
    }

    /* 2) Переносимый вариант: панель лежит рядом с DLL (exe + _internal). */
    lstrcpynW(target, g_dir, MAX_PATH);
    lstrcatW(target, L"Пневмотрубки.exe");
    if (GetFileAttributesW(target) == INVALID_FILE_ATTRIBUTES) {
        /* 3) panel.bat рядом с DLL. */
        lstrcpynW(target, g_dir, MAX_PATH);
        lstrcatW(target, L"panel.bat");
    }
    if (GetFileAttributesW(target) == INVALID_FILE_ATTRIBUTES) {
        /* 4) Старый вариант: панель внутри ресурса DLL, распаковка в %LOCALAPPDATA%. */
        if (!extract_panel(target, MAX_PATH)) {
            lstrcpynW(target, g_dir, MAX_PATH);
            lstrcatW(target, L"panel.bat");
            if (GetFileAttributesW(target) == INVALID_FILE_ATTRIBUTES) {
                logline("панель не найдена рядом с DLL");
                MessageBoxW(NULL, L"Рядом с tube_lib.dll нет Пневмотрубки.exe.\n"
                                   L"Скопируйте папку «Пневмотрубки» целиком и запустите "
                                   L"install_simple.bat заново.",
                            L"Пневмотрубки", MB_ICONERROR | MB_OK);
                return;
            }
        }
    }
    ShellExecuteW(NULL, L"open", target, NULL, g_dir, SW_SHOWNORMAL);
}
