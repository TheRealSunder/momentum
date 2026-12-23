#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <shellapi.h>

#include "reminders.hpp"

#include <cwchar>
#include <cstdint>
#include <string_view>

namespace fs = std::filesystem;

constexpr UINT tray_message = WM_APP + 1;
constexpr UINT diagnostic_message = WM_APP + 3;
constexpr UINT task_refresh_message = WM_APP + 4;
constexpr UINT task_count_message = WM_APP + 5;
constexpr UINT_PTR reminder_timer = 1;
constexpr UINT_PTR task_badge_timer = 2;
constexpr UINT dashboard_command = 1;
constexpr UINT review_command = 2;
constexpr UINT morning_command = 3;
constexpr UINT add_command = 6;
constexpr UINT settings_command = 7;
constexpr UINT pause_command = 8;
constexpr UINT review_due_message = WM_APP + 6;
constexpr UINT reminder_command = 4;
constexpr UINT exit_command = 5;

struct Options {
    fs::path app;
    fs::path python;
    fs::path data;
    std::wstring diagnostic_id;
    std::wstring test_event;
    bool logon = false;
    bool stop = false;

};

Options parse_options(int argc, wchar_t** argv) {
    Options options;
    for (int index = 1; index < argc; ++index) {
        const std::wstring_view argument(argv[index]);
        auto value = [&]() {
            if (++index == argc) throw std::runtime_error("Missing command-line value");
            return argv[index];
        };
        if (argument == L"--app") options.app = value();
        else if (argument == L"--python") options.python = value();
        else if (argument == L"--data") options.data = value();
        else if (argument == L"--diagnostic") options.diagnostic_id = value();
        else if (argument == L"--test-event") options.test_event = value();
        else if (argument == L"--login") options.logon = true;
        else if (argument == L"--stop") options.stop = true;

        else throw std::runtime_error("Unknown command-line option");
    }
    if (options.diagnostic_id.find_first_not_of(
            L"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") != std::wstring::npos
        || options.diagnostic_id.size() > 64) throw std::runtime_error("Invalid diagnostic instance ID");
    if (!options.test_event.empty() && options.diagnostic_id.empty())
        throw std::runtime_error("Test events require a diagnostic instance");
    if (!options.stop && options.test_event.empty()
        && (!options.app.is_absolute() || !options.data.is_absolute()
            || !options.python.is_absolute() || !fs::is_regular_file(options.app / L"desktop.py")
            || !fs::is_regular_file(options.python)))
        throw std::runtime_error("Provide absolute --app, --python and --data paths");
    return options;
}

std::wstring wide(const std::string& value) {
    if (value.empty()) return {};
    const int size = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, value.data(),
                                         static_cast<int>(value.size()), nullptr, 0);
    if (!size) throw std::runtime_error("Expected UTF-8 reminder text");
    std::wstring result(size, L'\0');
    MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, value.data(),
                        static_cast<int>(value.size()), result.data(), size);
    return result;
}

std::wstring quote_argument(std::wstring_view value) {
    std::wstring result = L"\"";
    size_t slashes = 0;
    for (const auto character : value) {
        if (character == L'\\') {
            ++slashes;
            continue;
        }
        result.append(slashes * (character == L'"' ? 2 : 1), L'\\');
        if (character == L'"') result += L'\\';
        result += character;
        slashes = 0;
    }
    result.append(2 * slashes, L'\\');
    return result + L'"';
}

HICON task_badge(std::wstring_view label) {
    constexpr int size = 32;
    BITMAPINFO info{};
    info.bmiHeader.biSize = sizeof(info.bmiHeader);
    info.bmiHeader.biWidth = size;
    info.bmiHeader.biHeight = -size;
    info.bmiHeader.biPlanes = 1;
    info.bmiHeader.biBitCount = 32;
    void* pixels = nullptr;
    HBITMAP color = CreateDIBSection(nullptr, &info, DIB_RGB_COLORS, &pixels, nullptr, 0);
    const BYTE empty_mask[size * size / 8]{};
    HBITMAP mask = CreateBitmap(size, size, 1, 1, empty_mask);
    HDC dc = CreateCompatibleDC(nullptr);
    HICON icon = nullptr;
    if (color && mask && dc) {
        const auto original_bitmap = SelectObject(dc, color);
        const auto original_font = SelectObject(dc, GetStockObject(DEFAULT_GUI_FONT));
        RECT bounds{0, 0, size, size};
        HBRUSH background = CreateSolidBrush(RGB(44, 50, 62));
        if (background) {
            FillRect(dc, &bounds, background);
            DeleteObject(background);
        }
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, RGB(136, 192, 208));
        HFONT font = CreateFontW(label.size() > 2 ? -15 : -23, 0, 0, 0, FW_BOLD, FALSE, FALSE, FALSE,
                                 DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                                 ANTIALIASED_QUALITY, DEFAULT_PITCH, L"Segoe UI");
        if (font) SelectObject(dc, font);
        DrawTextW(dc, label.data(), static_cast<int>(label.size()), &bounds,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
        GdiFlush();
        auto* bitmap = static_cast<std::uint32_t*>(pixels);
        for (int index = 0; index < size * size; ++index) bitmap[index] |= 0xff000000U;
        SelectObject(dc, original_font);
        SelectObject(dc, original_bitmap);
        if (font) DeleteObject(font);
        ICONINFO icon_info{TRUE, 0, 0, mask, color};
        icon = CreateIconIndirect(&icon_info);
    }
    if (dc) DeleteDC(dc);
    if (mask) DeleteObject(mask);
    if (color) DeleteObject(color);
    return icon;
}

class Agent {
public:
    Agent(Options options, std::vector<Reminder> reminders, std::wstring reminder_error,
          UINT taskbar_created)
        : options_(std::move(options)), reminders_(std::move(reminders)),
          taskbar_created_(taskbar_created), reminder_error_(std::move(reminder_error)) {}

    void attach(HWND window) { window_ = window; }

    void start() {
        tray_.cbSize = sizeof(tray_);
        tray_.hWnd = window_;
        tray_.uID = 1;
        tray_.uFlags = NIF_ICON | NIF_TIP | NIF_MESSAGE;
        tray_.uCallbackMessage = tray_message;
        tray_.hIcon = LoadIconW(nullptr, MAKEINTRESOURCEW(32512));
        lstrcpynW(tray_.szTip, L"Sisyphus Electron", ARRAYSIZE(tray_.szTip));
        if (!diagnostic()) {
            Shell_NotifyIconW(NIM_ADD, &tray_);
            power_notifications_ = RegisterSuspendResumeNotification(window_, DEVICE_NOTIFY_WINDOW_HANDLE);
        }
        if (options_.logon) {
            login_refresh_ = true;
            if (!diagnostic()) launch(L"--login");
        }
        arm_timer(std::time(nullptr));
        queue_task_badge();
    }

    LRESULT handle(UINT message, WPARAM parameter, LPARAM flags) {
        if (message == taskbar_created_) {
            if (!diagnostic()) Shell_NotifyIconW(NIM_ADD, &tray_);
            return 0;
        }
        switch (message) {
            case WM_POWERBROADCAST:
                if (parameter == PBT_APMSUSPEND && !suspended_) {
                    suspended_ = true;
                    KillTimer(window_, reminder_timer);
                    KillTimer(window_, task_badge_timer);
                    ++task_generation_;
                } else if (parameter == PBT_APMRESUMEAUTOMATIC
                           || (parameter == PBT_APMRESUMESUSPEND && suspended_)) {
                    suspended_ = false;
                    arm_timer(std::time(nullptr));
                    queue_task_badge();
                }
                return TRUE;
            case WM_TIMECHANGE:
                _tzset();
                arm_timer(std::time(nullptr));
                queue_task_badge();
                return 0;
            case WM_TIMER:
                if (parameter == reminder_timer) fire_reminders(std::time(nullptr));
                if (parameter == task_badge_timer) {
                    KillTimer(window_, task_badge_timer);
                    launch(L"--task-badge", std::to_wstring(task_generation_), false);
                }
                return 0;
            case task_refresh_message:
                queue_task_badge();
                return 0;
            case task_count_message:
                if (!diagnostic()) show_task_count(parameter, static_cast<std::uint64_t>(flags));
                return 0;
            case review_due_message:
                if (!diagnostic() && !suspended_ && parameter != review_day_
                    && static_cast<std::uint64_t>(flags) == task_generation_) {
                    review_day_ = parameter;
                    if (!login_refresh_) launch(L"--auto-review");
                }
                return 0;
            case tray_message:
                if (flags == WM_RBUTTONUP || flags == WM_CONTEXTMENU) show_menu();
                if (flags == WM_LBUTTONUP) launch(L"--dashboard");
                if (flags == NIN_BALLOONUSERCLICK) launch(L"--reminder", latest_reminders_);
                return 0;
            case diagnostic_message:
                return diagnostic() ? simulate(parameter) : 0;
            case WM_DESTROY:
                KillTimer(window_, reminder_timer);
                KillTimer(window_, task_badge_timer);
                if (power_notifications_) UnregisterSuspendResumeNotification(power_notifications_);
                if (!diagnostic()) Shell_NotifyIconW(NIM_DELETE, &tray_);
                if (badge_) DestroyIcon(badge_);
                PostQuitMessage(0);
                return 0;
            default:
                return DefWindowProcW(window_, message, parameter, flags);
        }
    }

private:
    bool diagnostic() const { return !options_.diagnostic_id.empty(); }

    void queue_task_badge() {
        if (diagnostic() || suspended_) return;
        ++task_generation_;
        SetTimer(window_, task_badge_timer, 150, nullptr);
    }

    void show_task_count(WPARAM count, std::uint64_t result) {
        // The high word identifies the refresh. The low 32 bits give seconds until the next day boundary or review.
        if ((result >> 32) != task_generation_ || suspended_) return;
        login_refresh_ = false;
        const auto delay = static_cast<std::uint32_t>(result);
        const bool valid = count != static_cast<WPARAM>(-1);
        const HICON new_badge = valid ? task_badge(count > 99 ? L"99+" : std::to_wstring(count)) : nullptr;
        const std::wstring tooltip = valid ? L"Sisyphus Electron · " + std::to_wstring(count)
            + (count == 1 ? L" task remaining today" : L" tasks remaining today")
            : L"Sisyphus Electron · Task count unavailable";
        tray_.hIcon = new_badge ? new_badge : LoadIconW(nullptr, MAKEINTRESOURCEW(32512));
        lstrcpynW(tray_.szTip, tooltip.c_str(), ARRAYSIZE(tray_.szTip));
        Shell_NotifyIconW(NIM_MODIFY, &tray_);
        if (badge_) DestroyIcon(badge_);
        badge_ = new_badge;
        if (delay > 0 && delay <= 172800) {
            ++task_generation_;
            SetTimer(window_, task_badge_timer, delay * 1000, nullptr);
        }
    }

    void launch(std::wstring_view mode, std::wstring_view text = {}, bool report_failure = true) {
        std::wstring command = quote_argument(options_.python.native()) + L' '
            + quote_argument((options_.app / L"desktop.py").native()) + L' ' + std::wstring(mode);
        if (!text.empty()) command += L"=" + quote_argument(text);
        STARTUPINFOW startup{};
        startup.cb = sizeof(startup);
        PROCESS_INFORMATION process{};
        if (CreateProcessW(options_.python.c_str(), command.data(), nullptr, nullptr,
                           FALSE, CREATE_NO_WINDOW, nullptr, options_.app.c_str(), &startup, &process)) {
            CloseHandle(process.hThread);
            CloseHandle(process.hProcess);
        } else if (report_failure) {
            MessageBoxW(window_, L"Could not start the Sisyphus Electron launcher.", L"Sisyphus", MB_ICONWARNING);
        }
    }

    void show_menu() {
        const HMENU menu = CreatePopupMenu();
        if (!menu) return;
        AppendMenuW(menu, MF_STRING, dashboard_command, L"Open dashboard");
        AppendMenuW(menu, MF_STRING, morning_command, L"Morning check-in");
        AppendMenuW(menu, MF_STRING, review_command, L"Review evening");
        AppendMenuW(menu, MF_STRING, add_command, L"Add task");
        AppendMenuW(menu, MF_STRING, settings_command, L"Appearance");
        AppendMenuW(menu, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(menu, MF_STRING, pause_command, paused_ ? L"Resume reminders" : L"Pause reminders");
        if (!reminder_error_.empty())
            AppendMenuW(menu, MF_STRING, reminder_command, L"Reminder configuration error");
        else if (!latest_reminders_.empty())
            AppendMenuW(menu, MF_STRING, reminder_command, L"Latest reminders");
        AppendMenuW(menu, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(menu, MF_STRING, exit_command, L"Exit agent");
        POINT cursor{};
        GetCursorPos(&cursor);
        SetForegroundWindow(window_);
        const UINT choice = TrackPopupMenu(
            menu, TPM_RETURNCMD | TPM_RIGHTBUTTON, cursor.x, cursor.y, 0, window_, nullptr);
        DestroyMenu(menu);
        PostMessageW(window_, WM_NULL, 0, 0);
        if (choice == dashboard_command) launch(L"--dashboard");
        else if (choice == review_command) launch(L"--evening");
        else if (choice == morning_command) launch(L"--morning");
        else if (choice == add_command) launch(L"--add-task");
        else if (choice == settings_command) launch(L"--appearance");
        else if (choice == pause_command) {
            paused_ = !paused_;
            arm_timer(std::time(nullptr));
        }
        else if (choice == reminder_command)
            launch(L"--reminder", reminder_error_.empty() ? latest_reminders_ : reminder_error_);
        else if (choice == exit_command) DestroyWindow(window_);
    }

    void arm_timer(std::time_t now) {
        KillTimer(window_, reminder_timer);
        next_alarm_ = 0;
        if (suspended_ || paused_) return;
        for (const auto& reminder : reminders_) {
            const auto next = next_occurrence(reminder, now);
            if (next > now && (!next_alarm_ || next < next_alarm_)) next_alarm_ = next;
        }
        if (next_alarm_) {
            const auto wait = (next_alarm_ - now) * 1000;
            SetTimer(window_, reminder_timer,
                     static_cast<UINT>(std::min<std::time_t>(wait, USER_TIMER_MAXIMUM)), nullptr);
        }
    }

    void fire_reminders(std::time_t now) {
        if (suspended_ || !next_alarm_ || now < next_alarm_) return;
        std::wstring messages;
        // A substantially late timer can be a stale delivery after a sleep or clock change.
        if (now - next_alarm_ < 60) {
            for (auto& reminder : reminders_) {
                if (next_occurrence(reminder, next_alarm_ - 1) != next_alarm_) continue;
                reminder.last_day = local_day(next_alarm_);
                if (!messages.empty()) messages += L"\n";
                messages += wide(reminder.message);
            }
        }
        if (!messages.empty()) {
            latest_reminders_ = std::move(messages);
            if (!diagnostic()) {
                NOTIFYICONDATAW balloon = tray_;
                balloon.uFlags = NIF_INFO;
                balloon.dwInfoFlags = NIIF_INFO;
                lstrcpynW(balloon.szInfoTitle, L"Sisyphus reminder", ARRAYSIZE(balloon.szInfoTitle));
                const auto display = latest_reminders_.size() < ARRAYSIZE(balloon.szInfo)
                    ? latest_reminders_ : latest_reminders_.substr(0, 222) + L"… Open to see all reminders.";
                lstrcpynW(balloon.szInfo, display.c_str(), ARRAYSIZE(balloon.szInfo));
                Shell_NotifyIconW(NIM_MODIFY, &balloon);
            }
        }
        arm_timer(now);
    }

    LRESULT simulate(WPARAM event) {
        switch (event) {
            case 1: return handle(WM_POWERBROADCAST, PBT_APMSUSPEND, 0);
            case 2: return handle(WM_POWERBROADCAST, PBT_APMRESUMEAUTOMATIC, 0);
            case 3: return handle(WM_QUERYENDSESSION, 0, 0);
            case 4: handle(WM_ENDSESSION, FALSE, 0); return 1;
            case 5: handle(WM_ENDSESSION, TRUE, 0); return 1;
            case 6: return next_alarm_ > 0;
            case 7: {
                if (suspended_ || !next_alarm_) return 0;
                latest_reminders_.clear();
                fire_reminders(next_alarm_);
                const bool delivered = !latest_reminders_.empty();
                arm_timer(std::time(nullptr));
                return delivered;
            }
            case 8: latest_reminders_.clear(); return 1;
            case 9: return !latest_reminders_.empty();
            case 10: return !reminder_error_.empty();
            case 11: {
                const auto icon = task_badge(L"99+");
                return icon && DestroyIcon(icon);
            }
            default: return 0;
        }
    }

    Options options_;
    std::vector<Reminder> reminders_;
    UINT taskbar_created_;
    HWND window_ = nullptr;
    HPOWERNOTIFY power_notifications_ = nullptr;
    NOTIFYICONDATAW tray_{};
    HICON badge_ = nullptr;
    std::uint32_t task_generation_ = 0;
    bool suspended_ = false;
    bool paused_ = false;
    bool login_refresh_ = false;
    WPARAM review_day_ = 0;
    std::time_t next_alarm_ = 0;
    std::wstring latest_reminders_;
    std::wstring reminder_error_;
};

LRESULT CALLBACK dispatch(HWND window, UINT message, WPARAM parameter, LPARAM flags) {
    if (message == WM_NCCREATE) {
        const auto* create = reinterpret_cast<CREATESTRUCTW*>(flags);
        static_cast<Agent*>(create->lpCreateParams)->attach(window);
        SetWindowLongPtrW(window, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(create->lpCreateParams));
    }
    const auto agent = reinterpret_cast<Agent*>(GetWindowLongPtrW(window, GWLP_USERDATA));
    if (agent && message == WM_CREATE) {
        agent->start();
        return 0;
    }
    if (agent && message != WM_NCCREATE && message != WM_GETMINMAXINFO)
        return agent->handle(message, parameter, flags);
    return DefWindowProcW(window, message, parameter, flags);
}

bool same_executable(HWND window) {
    DWORD pid = 0;
    GetWindowThreadProcessId(window, &pid);
    const HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (!process) return false;
    wchar_t current[32768]{}, target[32768]{};
    DWORD count = ARRAYSIZE(target);
    const bool match = GetModuleFileNameW(nullptr, current, ARRAYSIZE(current))
        && QueryFullProcessImageNameW(process, 0, target, &count) && _wcsicmp(current, target) == 0;
    CloseHandle(process);
    return match;
}

int control(const Options& options, const std::wstring& name) {
    const HWND window = FindWindowW(name.c_str(), nullptr);
    if (!window || !same_executable(window)) return options.stop ? 0 : 3;
    DWORD pid = 0;
    GetWindowThreadProcessId(window, &pid);
    if (options.stop) {
        const HANDLE process = OpenProcess(SYNCHRONIZE, FALSE, pid);
        const bool posted = PostMessageW(window, WM_CLOSE, 0, 0) != 0;
        const bool exited = process && WaitForSingleObject(process, 5000) == WAIT_OBJECT_0;
        if (process) CloseHandle(process);
        return posted && (exited || !process) ? 0 : 3;
    }
    const std::vector<std::wstring> events = {
        L"sleep", L"resume", L"query", L"cancel", L"end", L"timer-armed", L"fire", L"dismiss",
        L"delivered", L"invalid-reminders", L"task-badge"
    };
    const auto match = std::find(events.begin(), events.end(), options.test_event);
    if (match == events.end()) return 2;
    DWORD_PTR result = 0;
    const auto parameter = static_cast<WPARAM>(match - events.begin() + 1);
    return SendMessageTimeoutW(window, diagnostic_message, parameter, 0, SMTO_ABORTIFHUNG, 2000, &result)
        && result ? 0 : 3;
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE, PWSTR, int) {
    int count = 0;
    auto arguments = CommandLineToArgvW(GetCommandLineW(), &count);
    if (!arguments) return 2;
    Options options;
    try {
        options = parse_options(count, arguments);
    } catch (const std::exception& error) {
        LocalFree(arguments);
        if (options.diagnostic_id.empty())
            MessageBoxA(nullptr, error.what(), "Sisyphus agent", MB_ICONERROR);
        return 2;
    }
    LocalFree(arguments);
    const std::wstring name = L"SisyphusElectronAgent.1" + (options.diagnostic_id.empty()
        ? std::wstring{} : L"." + options.diagnostic_id);
    if (options.stop || !options.test_event.empty()) return control(options, name);
    const HANDLE singleton = CreateMutexW(nullptr, FALSE, (L"Local\\" + name).c_str());
    if (!singleton) return 2;
    if (GetLastError() == ERROR_ALREADY_EXISTS) {
        CloseHandle(singleton);
        return 0;
    }
    int status = 0;
    try {
        fs::create_directories(options.data);
        std::vector<Reminder> reminders;
        std::wstring reminder_error;
        try {
            reminders = read_reminders(options.app / L"config" / L"reminders.txt");
            for (const auto& reminder : reminders) wide(reminder.message);
        } catch (const std::exception& error) {
            reminders.clear();
            reminder_error = wide(error.what());
        }
        Agent agent(options, std::move(reminders), std::move(reminder_error),
                    RegisterWindowMessageW(L"TaskbarCreated"));
        WNDCLASSW window_class{};
        window_class.lpfnWndProc = dispatch;
        window_class.hInstance = instance;
        window_class.lpszClassName = name.c_str();
        if (!RegisterClassW(&window_class)
            || !CreateWindowExW(0, name.c_str(), L"Sisyphus", WS_OVERLAPPED, 0, 0, 0, 0,
                                nullptr, nullptr, instance, &agent))
            throw std::runtime_error("Could not create the agent event window");
        MSG message{};
        BOOL result = 0;
        while ((result = GetMessageW(&message, nullptr, 0, 0)) > 0) DispatchMessageW(&message);
        status = result == -1 ? 2 : static_cast<int>(message.wParam);
    } catch (const std::exception& error) {
        if (options.diagnostic_id.empty())
            MessageBoxA(nullptr, error.what(), "Sisyphus agent", MB_ICONERROR);
        status = 2;
    }
    CloseHandle(singleton);
    return status;
}