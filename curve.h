#ifndef CURVE_H
#define CURVE_H

#include <cmath>
#include <functional>
#include <vector>

#include "tenor.h"
#include "types.h"

constexpr int SEMI_ANNUAL_DAYS = 180;

inline std::vector<int> semiAnnualSchedule(int maturity) {
    std::vector<int> dates;
    if (maturity < SEMI_ANNUAL_DAYS) {
        dates.push_back(maturity);
        return dates;
    }
    for (int t = SEMI_ANNUAL_DAYS; t < maturity; t += SEMI_ANNUAL_DAYS) {
        dates.push_back(t);
    }
    dates.push_back(maturity);
    return dates;
}

inline double interpPillarLogDf(const std::vector<std::pair<int, double>>& pillars, int t) {
    if (t <= pillars.front().first) return pillars.front().second;
    if (t >= pillars.back().first) return pillars.back().second;
    for (size_t i = 0; i + 1 < pillars.size(); ++i) {
        int t0 = pillars[i].first, t1 = pillars[i + 1].first;
        if (t0 <= t && t <= t1) {
            double w = (t - t0) / static_cast<double>(t1 - t0);
            double ln0 = std::log(pillars[i].second);
            double ln1 = std::log(pillars[i + 1].second);
            return std::exp(ln0 + w * (ln1 - ln0));
        }
    }
    return pillars.back().second;
}

inline std::vector<double> bootstrapCash(const std::vector<Quote>& quotes) {
    std::vector<double> dfs;
    for (const auto& q : quotes) {
        dfs.push_back(1.0 / (1.0 + q.cashRate * dcf(0, q.days)));
    }
    return dfs;
}

inline std::vector<double> bootstrapSwap(const std::vector<Quote>& quotes) {
    std::vector<std::pair<int, double>> pillars = {{0, 1.0}};

    auto getDf = [&](int t) -> double {
        if (t == 0) return 1.0;
        for (const auto& p : pillars) {
            if (p.first == t) return p.second;
        }
        return interpPillarLogDf(pillars, t);
    };

    for (const auto& q : quotes) {
        int T = q.days;
        double p = q.swapRate;
        auto schedule = semiAnnualSchedule(T);

        if (T < SEMI_ANNUAL_DAYS) {
            pillars.push_back({T, 1.0 / (1.0 + p * dcf(0, T))});
            continue;
        }

        // Telescoping: floating leg PV = 1 - DF(T) for aligned semi-annual legs
        double aKnown = 0.0;
        int prev = 0;
        for (size_t i = 0; i + 1 < schedule.size(); ++i) {
            int pay = schedule[i];
            aKnown += getDf(pay) * dcf(prev, pay);
            prev = pay;
        }

        double dcfN = dcf(prev, schedule.back());
        pillars.push_back({T, (1.0 - p * aKnown) / (p * dcfN + 1.0)});
    }

    std::vector<double> result;
    for (const auto& q : quotes) {
        for (const auto& p : pillars) {
            if (p.first == q.days) result.push_back(p.second);
        }
    }
    return result;
}

inline int findSegment(const std::vector<int>& days, int t) {
    if (t <= days.front()) return 0;
    if (t >= days.back()) return static_cast<int>(days.size()) - 2;
    for (size_t i = 0; i + 1 < days.size(); ++i) {
        if (days[i] <= t && t <= days[i + 1]) return static_cast<int>(i);
    }
    return static_cast<int>(days.size()) - 2;
}

inline double lagrangeQuad(int t, int x0, double y0, int x1, double y1, int x2, double y2) {
    double l0 = (t - x1) * (t - x2) / static_cast<double>((x0 - x1) * (x0 - x2));
    double l1 = (t - x0) * (t - x2) / static_cast<double>((x1 - x0) * (x1 - x2));
    double l2 = (t - x0) * (t - x1) / static_cast<double>((x2 - x0) * (x2 - x1));
    return y0 * l0 + y1 * l1 + y2 * l2;
}

inline double interpLogDf(const std::vector<int>& days, const std::vector<double>& logDfs,
                          int t, Interp method) {
    if (t <= days.front()) return std::exp(logDfs.front());
    if (t >= days.back()) return std::exp(logDfs.back());

    int i = findSegment(days, t);
    bool useLinear = method == Interp::Linear || i == 0 || i >= static_cast<int>(days.size()) - 2;
    if (useLinear) {
        double w = (t - days[i]) / static_cast<double>(days[i + 1] - days[i]);
        return std::exp(logDfs[i] + w * (logDfs[i + 1] - logDfs[i]));
    }

    double w = (days[i + 1] - t) / static_cast<double>(days[i + 1] - days[i]);
    double qi = lagrangeQuad(t, days[i - 1], logDfs[i - 1], days[i], logDfs[i],
                             days[i + 1], logDfs[i + 1]);
    double qip1 = lagrangeQuad(t, days[i], logDfs[i], days[i + 1], logDfs[i + 1],
                               days[i + 2], logDfs[i + 2]);
    return std::exp(w * qi + (1.0 - w) * qip1);
}

inline std::function<double(int)> makeDfFn(const std::vector<int>& days,
                                           const std::vector<double>& pillarDfs,
                                           Interp method) {
    std::vector<double> logDfs;
    for (double df : pillarDfs) logDfs.push_back(std::log(df));
    return [=](int t) { return interpLogDf(days, logDfs, t, method); };
}

inline double forwardRate(const std::function<double(int)>& dfFn, int t1, int t2) {
    return (dfFn(t1) / dfFn(t2) - 1.0) / dcf(t1, t2);
}

#endif
