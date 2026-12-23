#pragma once

#include <algorithm>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>

struct Reminder {
    int hour;
    int minute;
    std::string id;
    std::string message;
    int last_day = 0;
};

inline std::vector<Reminder> read_reminders(const std::filesystem::path& path) {
    std::ifstream file(path, std::ios::binary);
    if (!file) {
        if (!std::filesystem::exists(path)) return {};
        throw std::runtime_error("Cannot read reminders.txt");
    }
    std::vector<Reminder> reminders;
    std::string line;
    unsigned number = 0;
    while (std::getline(file, line)) {
        ++number;
        if (number == 1 && line.compare(0, 3, "\xef\xbb\xbf") == 0) line.erase(0, 3);
        const auto first = line.find_first_not_of(" \t\r");
        if (first == std::string::npos || line[first] == '#') continue;
        line = line.substr(first, line.find_last_not_of(" \t\r") - first + 1);
        const auto bar = line.find('|', 6);
        if (line.size() > 8 && line[2] == ':' && line[5] == '|' && bar != std::string::npos) {
            const std::string digits = line.substr(0, 2) + line.substr(3, 2);
            const std::string id = line.substr(6, bar - 6);
            const std::string message = line.substr(bar + 1);
            if (digits.find_first_not_of("0123456789") == std::string::npos && !id.empty()
                && id[0] >= 'a' && id[0] <= 'z'
                && id.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789_") == std::string::npos
                && message.find_first_not_of(" \t") != std::string::npos
                && message.find('|') == std::string::npos && message.size() <= 200
                && std::none_of(reminders.begin(), reminders.end(),
                    [&](const Reminder& existing) { return existing.id == id; })) {
                const int hour = std::stoi(digits.substr(0, 2));
                const int minute = std::stoi(digits.substr(2));
                if (hour < 24 && minute < 60) {
                    reminders.push_back({hour, minute, id, message});
                    continue;
                }
            }
        }
        throw std::runtime_error("reminders.txt line " + std::to_string(number)
                                 + " expects HH:MM|unique_id|message (200 UTF-8 bytes maximum)");
    }
    if (file.bad()) throw std::runtime_error("Cannot finish reading reminders.txt");
    return reminders;
}

inline std::tm local_time(std::time_t now) {
    std::tm result{};
    localtime_s(&result, &now);
    return result;
}

inline int local_day(std::time_t now) {
    const auto local = local_time(now);
    return (local.tm_year + 1900) * 1000 + local.tm_yday;
}

inline std::time_t next_occurrence(const Reminder& reminder, std::time_t now) {
    for (int offset = 0; offset < 3; ++offset) {
        auto local = local_time(now);
        local.tm_mday += offset;
        local.tm_hour = reminder.hour;
        local.tm_min = reminder.minute;
        local.tm_sec = 0;
        local.tm_isdst = -1;
        const auto candidate = std::mktime(&local);
        if (candidate > now && local.tm_hour == reminder.hour && local.tm_min == reminder.minute
            && local_day(candidate) != reminder.last_day) return candidate;
    }
    return 0;
}
