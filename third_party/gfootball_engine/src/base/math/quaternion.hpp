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

// written by bastiaan konings schuiling 2008 - 2014
// this work is public domain. the code is undocumented, scruffy, untested, and should generally not be used for anything important.
// i do not offer support, so don't ask. to be used for inspiration :)

#ifndef _hpp_bluntmath_quaternion
#define _hpp_bluntmath_quaternion

#include <cmath>
#include <iostream>

#include "bluntmath.hpp"

namespace blunted {

  class Vector3;
  class Matrix3;

  static real QUATERNION_IDENTITY[4] = { 0, 0, 0, 1 };

  class Quaternion {

    public:
      inline Quaternion() {
        elements[0] = 0;
        elements[1] = 0;
        elements[2] = 0;
        elements[3] = 1;
      }
      Quaternion(real x, real y, real z, real w);
      Quaternion(real values[4]);

      void Set(real x, real y, real z, real w);
      void Set(const Quaternion &quat);
      void Set(const Matrix3 &mat);

      // ----- operator overloading
      bool operator != (const Quaternion &fac) const;
      const Quaternion operator * (float scale) const;
      Vector3 operator * (const Vector3 &fac) const;
      void operator = (const Vector3 &vec);

      Quaternion operator * (const Quaternion &fac) const;
      Quaternion operator + (const Quaternion &q2) const;
      Quaternion operator - (const Quaternion &q2) const;
      Quaternion operator - () const;

      // ----- mathematics
      Quaternion GetInverse() const;
      void ConstructMatrix(Matrix3 &rotation) const;
      void GetAngles(real &X, real &Y, real &Z) const;
      void SetAngles(real X, real Y, real Z);
      void GetAngleAxis(radian &rfangle, Vector3 &rkaxis) const;
      void SetAngleAxis(const radian &rfangle, const Vector3 &rkaxis);
      void conjugate();
      Quaternion conjugate_get() const;
      void scale(const real fac);
      real GetMagnitude() const;
      void Normalize();
      Quaternion GetNormalized() const;
      float GetDotProduct(const Quaternion &subject) const;
      Quaternion GetLerped(float bias, const Quaternion &to) const; // bias > 1 can extrapolate small angles in a hacky, incorrect way *edit: is that so? i'm not so sure
      Quaternion GetSlerped(float bias, const Quaternion &to) const;
      Quaternion GetRotationTo(const Quaternion &to) const;
      Quaternion GetRotationMultipliedBy(float factor) const;
      radian GetRotationAngle(const Quaternion &to) const {
        return 2.0f * std::acos(clamp(this->GetDotProduct(to), -1.0f, 1.0f));
      }
      float MakeSameNeighborhood(const Quaternion &src); // returns dot product as added bonus! ;)

      real elements[4];
  };

  inline Quaternion::Quaternion(real x, real y, real z, real w)
      : elements{x, y, z, w} {}

  inline Quaternion::Quaternion(real values[4])
      : elements{values[0], values[1], values[2], values[3]} {}

  inline void Quaternion::Set(real x, real y, real z, real w) {
    elements[0] = x;
    elements[1] = y;
    elements[2] = z;
    elements[3] = w;
  }

  inline void Quaternion::Set(const Quaternion &quat) { *this = quat; }

  inline const Quaternion Quaternion::operator * (float scale) const {
    return Quaternion(elements[0] * scale, elements[1] * scale, elements[2] * scale, elements[3] * scale);
  }

  inline Quaternion Quaternion::operator * (const Quaternion &fac) const {
    return Quaternion(
        elements[3] * fac.elements[0] + elements[0] * fac.elements[3] + elements[1] * fac.elements[2] - elements[2] * fac.elements[1],
        elements[3] * fac.elements[1] + elements[1] * fac.elements[3] + elements[2] * fac.elements[0] - elements[0] * fac.elements[2],
        elements[3] * fac.elements[2] + elements[2] * fac.elements[3] + elements[0] * fac.elements[1] - elements[1] * fac.elements[0],
        elements[3] * fac.elements[3] - elements[0] * fac.elements[0] - elements[1] * fac.elements[1] - elements[2] * fac.elements[2]);
  }

  inline Quaternion Quaternion::operator + (const Quaternion &q2) const {
    return Quaternion(elements[0] + q2.elements[0], elements[1] + q2.elements[1], elements[2] + q2.elements[2], elements[3] + q2.elements[3]);
  }

  inline Quaternion Quaternion::operator - (const Quaternion &q2) const {
    return Quaternion(elements[0] - q2.elements[0], elements[1] - q2.elements[1], elements[2] - q2.elements[2], elements[3] - q2.elements[3]);
  }

  inline Quaternion Quaternion::operator - () const {
    return Quaternion(-elements[0], -elements[1], -elements[2], -elements[3]);
  }

  inline void Quaternion::scale(const real fac) {
    for (int i = 0; i < 4; i++) {
      elements[i] *= fac;
    }
  }

  inline void Quaternion::Normalize() {
    // http://stackoverflow.com/questions/11667783/quaternion-and-normalization
    double qmagsq = elements[0] * elements[0] + elements[1] * elements[1] + elements[2] * elements[2] + elements[3] * elements[3]; // squared magnitude
    if (qmagsq < 0.000001f) {
      Set(QUATERNION_IDENTITY[0], QUATERNION_IDENTITY[1], QUATERNION_IDENTITY[2], QUATERNION_IDENTITY[3]);
    } else if (std::fabs(1.0 - qmagsq) < 1.0) {
      // This approximation is exact only for a magnitude near 1. The source
      // above uses it for a difference of less than 2.107342e-08, but this
      // code always used it for a difference of less than 1. A change of the
      // limit changes the results of the simulation.
      scale(2.0 / (1.0 + qmagsq));
    } else {
      scale(1.0 / std::sqrt(qmagsq));
    }
  }

  inline Quaternion Quaternion::GetNormalized() const {
    Quaternion tmp(*this);
    tmp.Normalize();
    return tmp;
  }

  inline float Quaternion::GetDotProduct(const Quaternion &subject) const {
    return (elements[0] * subject.elements[0] + elements[1] * subject.elements[1] + elements[2] * subject.elements[2] + elements[3] * subject.elements[3]);
  }

  inline Quaternion Quaternion::GetLerped(float bias, const Quaternion &to) const {
    return (*this * (1 - bias) + to * bias).GetNormalized();
  }

  inline float Quaternion::MakeSameNeighborhood(const Quaternion &src) {
    float dot = GetDotProduct(src);
    if (dot < 0) {
      dot = -dot;
      *this = -*this;
    }
    return dot;
  }

  std::ostream& operator<<(std::ostream& os, const Quaternion& v);

}

#endif
