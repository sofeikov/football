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

#ifndef _HPP_BASE_INTRUSIVE_PTR
#define _HPP_BASE_INTRUSIVE_PTR

#include <cstddef>
#include <functional>
#include <type_traits>
#include <utility>

namespace blunted {

// A smart pointer to an object that keeps its own reference count.
//
// The class of the object must supply two functions that the compiler finds
// by the type of the argument:
//   void intrusive_ptr_add_ref(T* p);  // adds one reference
//   void intrusive_ptr_release(T* p);  // removes one reference; deletes the
//                                      // object when no reference is left
// RefCounted (types/refcounted.hpp) supplies them.
//
// Because the count is in the object, a raw pointer converts to an
// intrusive_ptr at any time, and all intrusive_ptr objects of one object
// share the count. The interface is that part of blunted::intrusive_ptr which
// the engine uses.
template <typename T>
class intrusive_ptr {
 public:
  typedef T element_type;

  constexpr intrusive_ptr() noexcept : ptr_(nullptr) {}
  constexpr intrusive_ptr(std::nullptr_t) noexcept : ptr_(nullptr) {}

  intrusive_ptr(T* p, bool add_ref = true) : ptr_(p) {
    if (ptr_ != nullptr && add_ref) intrusive_ptr_add_ref(ptr_);
  }

  intrusive_ptr(const intrusive_ptr& other) : ptr_(other.ptr_) {
    if (ptr_ != nullptr) intrusive_ptr_add_ref(ptr_);
  }

  // A pointer to a derived class converts to a pointer to its base class.
  template <typename U,
            typename = typename std::enable_if<
                std::is_convertible<U*, T*>::value>::type>
  intrusive_ptr(const intrusive_ptr<U>& other) : ptr_(other.get()) {
    if (ptr_ != nullptr) intrusive_ptr_add_ref(ptr_);
  }

  intrusive_ptr(intrusive_ptr&& other) noexcept : ptr_(other.ptr_) {
    other.ptr_ = nullptr;
  }

  ~intrusive_ptr() {
    if (ptr_ != nullptr) intrusive_ptr_release(ptr_);
  }

  // Copy and swap: the old object is released after the new one has its
  // reference, thus an assignment of a pointer to itself is safe.
  intrusive_ptr& operator=(const intrusive_ptr& other) {
    intrusive_ptr(other).swap(*this);
    return *this;
  }

  template <typename U>
  intrusive_ptr& operator=(const intrusive_ptr<U>& other) {
    intrusive_ptr(other).swap(*this);
    return *this;
  }

  intrusive_ptr& operator=(intrusive_ptr&& other) noexcept {
    intrusive_ptr(std::move(other)).swap(*this);
    return *this;
  }

  intrusive_ptr& operator=(T* p) {
    intrusive_ptr(p).swap(*this);
    return *this;
  }

  void reset() { intrusive_ptr().swap(*this); }
  void reset(T* p) { intrusive_ptr(p).swap(*this); }

  T* get() const noexcept { return ptr_; }
  T& operator*() const noexcept { return *ptr_; }
  T* operator->() const noexcept { return ptr_; }
  explicit operator bool() const noexcept { return ptr_ != nullptr; }

  void swap(intrusive_ptr& other) noexcept { std::swap(ptr_, other.ptr_); }

 private:
  T* ptr_;
};

template <typename T, typename U>
bool operator==(const intrusive_ptr<T>& a, const intrusive_ptr<U>& b) noexcept {
  return a.get() == b.get();
}
template <typename T, typename U>
bool operator!=(const intrusive_ptr<T>& a, const intrusive_ptr<U>& b) noexcept {
  return a.get() != b.get();
}
template <typename T, typename U>
bool operator==(const intrusive_ptr<T>& a, U* b) noexcept {
  return a.get() == b;
}
template <typename T, typename U>
bool operator!=(const intrusive_ptr<T>& a, U* b) noexcept {
  return a.get() != b;
}
template <typename T, typename U>
bool operator==(T* a, const intrusive_ptr<U>& b) noexcept {
  return a == b.get();
}
template <typename T, typename U>
bool operator!=(T* a, const intrusive_ptr<U>& b) noexcept {
  return a != b.get();
}
template <typename T>
bool operator==(const intrusive_ptr<T>& a, std::nullptr_t) noexcept {
  return a.get() == nullptr;
}
template <typename T>
bool operator!=(const intrusive_ptr<T>& a, std::nullptr_t) noexcept {
  return a.get() != nullptr;
}
template <typename T>
bool operator==(std::nullptr_t, const intrusive_ptr<T>& a) noexcept {
  return a.get() == nullptr;
}
template <typename T>
bool operator!=(std::nullptr_t, const intrusive_ptr<T>& a) noexcept {
  return a.get() != nullptr;
}
// Order by address, for use as a key in std::map and std::set.
template <typename T>
bool operator<(const intrusive_ptr<T>& a, const intrusive_ptr<T>& b) noexcept {
  return std::less<T*>()(a.get(), b.get());
}

template <typename T, typename U>
intrusive_ptr<T> static_pointer_cast(const intrusive_ptr<U>& p) {
  return intrusive_ptr<T>(static_cast<T*>(p.get()));
}

}  // namespace blunted

#endif
