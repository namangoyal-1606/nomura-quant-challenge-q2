#ifndef TYPES_H
#define TYPES_H

#include <string>

struct Quote {
    std::string tenor;
    int days;
    double cashRate;
    double swapRate;
};

struct SwapSpec {
    double fixedRate;
    int maturityDays;
    int fixedFreqMonths;
    int floatFreqMonths;
};

enum class Interp { Linear, AveragedQuadratic };

#endif
