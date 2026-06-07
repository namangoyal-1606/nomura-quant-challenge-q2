#ifndef TENOR_H
#define TENOR_H

#include <string>
#include <stdexcept>

inline double dcf(int t1, int t2) {
    return (t2 - t1) / 360.0;
}

inline int parseTenor(const std::string& s) {
    int n = std::stoi(s.substr(0, s.size() - 1));
    char unit = s.back();
    if (unit == 'D') return n;
    if (unit == 'W') return n * 7;
    if (unit == 'M') return n * 30;
    if (unit == 'Y') return n * 360;
    throw std::runtime_error("Unknown tenor: " + s);
}

inline int parseFreq(const std::string& s) {
    return std::stoi(s.substr(0, s.size() - 1));
}

#endif
