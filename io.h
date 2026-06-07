#ifndef IO_H
#define IO_H

#include <fstream>
#include <iomanip>
#include <sstream>
#include <string>
#include <vector>
#include <stdexcept>

#include "types.h"
#include "tenor.h"

inline std::vector<std::string> splitCsvLine(const std::string& line) {
    std::vector<std::string> parts;
    std::stringstream ss(line);
    std::string cell;
    while (std::getline(ss, cell, ',')) {
        parts.push_back(cell);
    }
    return parts;
}

inline void readInput(const std::string& path, std::vector<Quote>& quotes,
                      int& evalDays, SwapSpec& swap) {
    std::ifstream file(path);
    if (!file) throw std::runtime_error("Cannot open " + path);

    std::string line;
    std::getline(file, line);
    if (!line.empty() && line[0] == '\xEF') line = line.substr(3);
    int n = std::stoi(splitCsvLine(line)[0]);

    quotes.clear();
    for (int i = 0; i < n; ++i) {
        std::getline(file, line);
        auto p = splitCsvLine(line);
        Quote q;
        q.tenor = p[0];
        q.days = parseTenor(p[0]);
        q.cashRate = std::stod(p[1]) / 100.0;
        q.swapRate = std::stod(p[2]) / 100.0;
        quotes.push_back(q);
    }

    std::getline(file, line);
    evalDays = std::stoi(splitCsvLine(line)[0]);

    std::getline(file, line);
    auto p = splitCsvLine(line);
    swap.fixedRate = std::stod(p[0]) / 100.0;
    swap.maturityDays = parseTenor(p[1]);
    swap.fixedFreqMonths = parseFreq(p[2]);
    swap.floatFreqMonths = parseFreq(p[3]);
}

inline void writeOutput(const std::string& path, const std::vector<std::vector<double>>& rows) {
    std::ofstream file(path);
    if (!file) throw std::runtime_error("Cannot open " + path);
    file << std::fixed << std::setprecision(15);
    for (const auto& row : rows) {
        for (size_t i = 0; i < row.size(); ++i) {
            if (i > 0) file << ',';
            file << row[i];
        }
        file << '\n';
    }
}

#endif
