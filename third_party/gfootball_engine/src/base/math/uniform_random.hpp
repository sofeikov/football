// Copyright 2019 Google LLC & Bastiaan Konings
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.


#ifndef _HPP_BASE_MATH_UNIFORM_RANDOM
#define _HPP_BASE_MATH_UNIFORM_RANDOM

#include <random>

namespace blunted {

// Random numbers with a uniform distribution in the range [0, 1).
//
// The sequence for a seed is the same on all platforms and the same as that
// of boost::variate_generator<boost::mt19937, boost::uniform_real<float>>,
// which the engine used before. Thus a scenario with a given seed has the
// same results as before. std::uniform_real_distribution is not used: the
// C++ standard does not specify its algorithm, and each standard library
// gives other numbers.
//
// The object has only integer data. GameContext::ProcessState saves and
// restores it as bytes.
class UniformRandom {
 public:
  void seed(unsigned int value) { engine_.seed(value); }

  float operator()() {
    // 2^32, the number of values of the generator. The conversion of the
    // maximum (2^32 - 1) to float gives 2^32, and 1 more does not change it.
    const float divisor = static_cast<float>(std::mt19937::max()) + 1;
    for (;;) {
      // The conversion to float can round a large value up to 2^32. The
      // result is then 1.0, which is not in the range: get a new value.
      float result = static_cast<float>(engine_()) / divisor;
      if (result < 1.0f) return result;
    }
  }

 private:
  std::mt19937 engine_;
};

}  // namespace blunted

#endif
