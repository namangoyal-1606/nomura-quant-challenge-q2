#ifndef SWAP_H
#define SWAP_H

#include <vector>
#include <functional>

#include "curve.h"
#include "tenor.h"
#include "types.h"

constexpr double NOTIONAL = 100.0;

inline std::vector<int> paymentSchedule(int maturityDays, int freqMonths) {
    std::vector<int> dates;
    int step = freqMonths * 30;
    for (int t = step; t < maturityDays; t += step) dates.push_back(t);
    dates.push_back(maturityDays);
    return dates;
}

inline std::pair<double, double> priceSwap(const std::function<double(int)>& dfFn,
                                           const SwapSpec& swap) {
    auto fixedSched = paymentSchedule(swap.maturityDays, swap.fixedFreqMonths);
    auto floatSched = paymentSchedule(swap.maturityDays, swap.floatFreqMonths);

    double pvFixed = 0.0, pvFloat = 0.0;
    int prev = 0;
    for (int t : fixedSched) {
        pvFixed += NOTIONAL * swap.fixedRate * dcf(prev, t) * dfFn(t);
        prev = t;
    }

    prev = 0;
    for (int t : floatSched) {
        double accrual = dcf(prev, t);
        double f = forwardRate(dfFn, prev, t);
        pvFloat += NOTIONAL * f * accrual * dfFn(t);
        prev = t;
    }

    double annuity = 0.0;
    prev = 0;
    for (int t : fixedSched) {
        annuity += dfFn(t) * dcf(prev, t);
        prev = t;
    }

    double floatPv = 0.0;
    prev = 0;
    for (int t : floatSched) {
        double accrual = dcf(prev, t);
        double f = forwardRate(dfFn, prev, t);
        floatPv += f * accrual * dfFn(t);
        prev = t;
    }

    double par = floatPv / annuity;
    return {pvFloat - pvFixed, par};
}

#endif
