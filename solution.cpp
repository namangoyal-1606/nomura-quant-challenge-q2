#include <iostream>
#include <vector>

#include "curve.h"
#include "io.h"
#include "risk.h"
#include "swap.h"
#include "types.h"

int main() {
    try {
        std::vector<Quote> quotes;
        int evalDays = 0;
        SwapSpec swap;
        readInput("Input.csv", quotes, evalDays, swap);

        std::vector<int> days;
        for (const auto& q : quotes) days.push_back(q.days);

        auto cashDfs = bootstrapCash(quotes);
        auto swapDfs = bootstrapSwap(quotes);

        std::vector<double> q1, pv, par;
        for (const auto& pillarDfs : {cashDfs, swapDfs}) {
            for (Interp method : {Interp::Linear, Interp::AveragedQuadratic}) {
                auto dfFn = makeDfFn(days, pillarDfs, method);
                q1.push_back(dfFn(evalDays));
                auto result = priceSwap(dfFn, swap);
                pv.push_back(result.first);
                par.push_back(result.second);
            }
        }

        auto riskCashLin = computeRisk(quotes, cashDfs, true, Interp::Linear, swap);
        auto riskCashAq = computeRisk(quotes, cashDfs, true, Interp::AveragedQuadratic, swap);
        auto riskSwapLin = computeRisk(quotes, swapDfs, false, Interp::Linear, swap);
        auto riskSwapAq = computeRisk(quotes, swapDfs, false, Interp::AveragedQuadratic, swap);

        std::vector<std::vector<double>> rows;
        rows.push_back(q1);
        rows.push_back(pv);
        rows.push_back(par);
        for (int i = 0; i < static_cast<int>(quotes.size()); ++i) {
            rows.push_back({riskCashLin[i], riskCashAq[i], riskSwapLin[i], riskSwapAq[i]});
        }

        writeOutput("Output.csv", rows);

        std::cout << "Q1 DF(" << evalDays << "): ";
        for (double v : q1) std::cout << v << ' ';
        std::cout << "\nPV: ";
        for (double v : pv) std::cout << v << ' ';
        std::cout << "\nPar: ";
        for (double v : par) std::cout << v << ' ';
        std::cout << "\nOutput written to Output.csv\n";
    } catch (const std::exception& ex) {
        std::cerr << "Error: " << ex.what() << '\n';
        return 1;
    }
    return 0;
}
