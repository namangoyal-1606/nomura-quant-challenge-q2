#ifndef RISK_H
#define RISK_H

#include <cmath>
#include <map>
#include <vector>

#include "curve.h"
#include "swap.h"
#include "types.h"

inline double dLagrangeDYj(int t, const int* xNodes, int j) {
    int x0 = xNodes[0], x1 = xNodes[1], x2 = xNodes[2];
    if (j == 0) return (t - x1) * (t - x2) / static_cast<double>((x0 - x1) * (x0 - x2));
    if (j == 1) return (t - x0) * (t - x2) / static_cast<double>((x1 - x0) * (x1 - x2));
    return (t - x0) * (t - x1) / static_cast<double>((x2 - x0) * (x2 - x1));
}

inline std::vector<double> dDfDPillar(const std::vector<int>& days,
                                      const std::vector<double>& logDfs,
                                      int t, Interp method) {
    int n = static_cast<int>(days.size());
    std::vector<double> pillarDfs(n);
    for (int i = 0; i < n; ++i) pillarDfs[i] = std::exp(logDfs[i]);
    std::vector<double> d(n, 0.0);

    if (t <= days[0]) { d[0] = 1.0; return d; }
    if (t >= days.back()) { d[n - 1] = 1.0; return d; }
    for (int k = 0; k < n; ++k) {
        if (t == days[k]) { d[k] = 1.0; return d; }
    }

    int i = findSegment(days, t);
    bool useLinear = method == Interp::Linear || i == 0 || i >= n - 2;
    if (useLinear) {
        double alpha = (t - days[i]) / static_cast<double>(days[i + 1] - days[i]);
        double dfT = std::exp(logDfs[i] + alpha * (logDfs[i + 1] - logDfs[i]));
        d[i] = (1.0 - alpha) * dfT / pillarDfs[i];
        d[i + 1] = alpha * dfT / pillarDfs[i + 1];
        return d;
    }

    double w = (days[i + 1] - t) / static_cast<double>(days[i + 1] - days[i]);
    int nodesI[3] = {days[i - 1], days[i], days[i + 1]};
    int nodesIp1[3] = {days[i], days[i + 1], days[i + 2]};
    std::vector<double> dLn(n, 0.0);
    for (int lj = 0; lj < 3; ++lj) {
        dLn[i - 1 + lj] += w * dLagrangeDYj(t, nodesI, lj);
        dLn[i + lj] += (1.0 - w) * dLagrangeDYj(t, nodesIp1, lj);
    }
    double dfT = interpLogDf(days, logDfs, t, method);
    for (int j = 0; j < n; ++j) {
        if (dLn[j] != 0.0) d[j] = dfT * dLn[j] / pillarDfs[j];
    }
    return d;
}

inline std::vector<std::vector<double>> cashBootstrapJacobian(const std::vector<Quote>& quotes) {
    int n = static_cast<int>(quotes.size());
    std::vector<std::vector<double>> jac(n, std::vector<double>(n, 0.0));
    for (int i = 0; i < n; ++i) {
        double df = 1.0 / (1.0 + quotes[i].cashRate * dcf(0, quotes[i].days));
        jac[i][i] = -dcf(0, quotes[i].days) * df * df;
    }
    return jac;
}

inline void interpWithJacobian(const std::vector<int>& nodeDays,
                               const std::vector<double>& nodeDfs,
                               const std::vector<std::vector<double>>& dNode,
                               int t, double& dfOut, std::vector<double>& dDfOut) {
    int n = static_cast<int>(dNode[0].size());
    dDfOut.assign(n, 0.0);
    if (t <= nodeDays.front()) { dfOut = nodeDfs.front(); dDfOut = dNode.front(); return; }
    if (t >= nodeDays.back()) { dfOut = nodeDfs.back(); dDfOut = dNode.back(); return; }

    for (size_t i = 0; i + 1 < nodeDays.size(); ++i) {
        if (nodeDays[i] <= t && t <= nodeDays[i + 1]) {
            double alpha = (t - nodeDays[i]) / static_cast<double>(nodeDays[i + 1] - nodeDays[i]);
            double lnDf = std::log(nodeDfs[i]) + alpha * (std::log(nodeDfs[i + 1]) - std::log(nodeDfs[i]));
            dfOut = std::exp(lnDf);
            double coeffI = (1.0 - alpha) * dfOut / nodeDfs[i];
            double coeffIp1 = alpha * dfOut / nodeDfs[i + 1];
            for (int q = 0; q < n; ++q) {
                dDfOut[q] = coeffI * dNode[i][q] + coeffIp1 * dNode[i + 1][q];
            }
            return;
        }
    }
    dfOut = nodeDfs.back();
    dDfOut = dNode.back();
}

inline void swapBootstrapJacobian(const std::vector<Quote>& quotes,
                                  std::vector<std::vector<double>>& dDfsDP,
                                  std::vector<std::vector<double>>& dDfsDDfs,
                                  std::vector<double>& dfs) {
    int n = static_cast<int>(quotes.size());
    std::vector<int> days(n);
    for (int i = 0; i < n; ++i) days[i] = quotes[i].days;

    dfs.assign(n, 0.0);
    dDfsDP.assign(n, std::vector<double>(n, 0.0));
    dDfsDDfs.assign(n, std::vector<double>(n, 0.0));

    for (int k = 0; k < n; ++k) {
        int T = quotes[k].days;
        double p = quotes[k].swapRate;
        auto schedule = semiAnnualSchedule(T);

        if (T < SEMI_ANNUAL_DAYS) {
            dfs[k] = 1.0 / (1.0 + p * dcf(0, T));
            dDfsDP[k][k] = -dcf(0, T) * dfs[k] * dfs[k];
            continue;
        }

        std::vector<int> nodeDays = {0};
        std::vector<double> nodeDfs = {1.0};
        std::vector<std::vector<double>> dNode(k + 1, std::vector<double>(n, 0.0));
        for (int j = 0; j < k; ++j) {
            nodeDays.push_back(days[j]);
            nodeDfs.push_back(dfs[j]);
            dNode[j + 1][j] = 1.0;
        }

        double aKnown = 0.0;
        std::vector<double> dAk(n, 0.0);
        int prev = 0;

        for (size_t idx = 0; idx + 1 < schedule.size(); ++idx) {
            int pay = schedule[idx];
            double dcfP = dcf(prev, pay);
            double dfP;
            std::vector<double> dDfP;
            interpWithJacobian(nodeDays, nodeDfs, dNode, pay, dfP, dDfP);
            aKnown += dfP * dcfP;
            for (int q = 0; q < n; ++q) {
                dAk[q] += dcfP * dDfP[q];
            }
            prev = pay;
        }

        double dcfN = dcf(prev, schedule.back());
        double num = 1.0 - p * aKnown;
        double den = p * dcfN + 1.0;
        dfs[k] = num / den;
        dDfsDP[k][k] = (-aKnown * den - num * dcfN) / (den * den);

        for (int j = 0; j < k; ++j) {
            dDfsDDfs[k][j] = -p * dAk[j] / den;
        }
    }
}

inline std::vector<double> computeRisk(const std::vector<Quote>& quotes,
                                       const std::vector<double>& pillarDfs,
                                       bool isCash, Interp method,
                                       const SwapSpec& swap) {
    int n = static_cast<int>(quotes.size());
    std::vector<int> days(n);
    for (int i = 0; i < n; ++i) days[i] = quotes[i].days;

    std::vector<double> logDfs(n);
    for (int i = 0; i < n; ++i) logDfs[i] = std::log(pillarDfs[i]);

    std::vector<std::vector<double>> quoteToPillar;
    if (isCash) {
        quoteToPillar = cashBootstrapJacobian(quotes);
    } else {
        std::vector<std::vector<double>> dDfsDP, dDfsDDfs;
        std::vector<double> dummy;
        swapBootstrapJacobian(quotes, dDfsDP, dDfsDDfs, dummy);
        quoteToPillar.assign(n, std::vector<double>(n, 0.0));
        for (int k = 0; k < n; ++k) {
            for (int q = 0; q < n; ++q) {
                quoteToPillar[k][q] = dDfsDP[k][q];
                for (int j = 0; j < k; ++j) {
                    quoteToPillar[k][q] += dDfsDDfs[k][j] * quoteToPillar[j][q];
                }
            }
        }
    }

    auto fixedSched = paymentSchedule(swap.maturityDays, swap.fixedFreqMonths);
    auto floatSched = paymentSchedule(swap.maturityDays, swap.floatFreqMonths);

    std::map<int, double> dPvDdf;
    int prev = 0;
    for (int t : fixedSched) {
        dPvDdf[t] += -NOTIONAL * swap.fixedRate * dcf(prev, t);
        prev = t;
    }
    prev = 0;
    for (int t : floatSched) {
        dPvDdf[t] += -NOTIONAL;
        if (prev > 0) dPvDdf[prev] += NOTIONAL;
        prev = t;
    }

    std::vector<double> risks(n, 0.0);
    for (const auto& entry : dPvDdf) {
        int t = entry.first;
        double dPv = entry.second;
        auto dInterp = dDfDPillar(days, logDfs, t, method);
        for (int q = 0; q < n; ++q) {
            double dDfDq = 0.0;
            for (int j = 0; j < n; ++j) dDfDq += dInterp[j] * quoteToPillar[j][q];
            risks[q] += dPv * dDfDq;
        }
    }
    return risks;
}

#endif
