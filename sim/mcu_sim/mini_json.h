// Minimal JSON for the simulated Bridge wire format.
//
// Only what sim_bridge.py sends is supported: one flat object per line with
// string / integer / null values and one array of integers or strings, e.g.
//   {"type": "call", "id": 3, "method": "afla_status", "params": []}
// Kept dependency-free so the simulator builds on a bare Gazebo image.
#pragma once

#include <cctype>
#include <cstdint>
#include <map>
#include <string>
#include <vector>

namespace minijson {

struct Value {
  enum Kind { Null, Int, Str, Arr } kind = Null;
  int64_t i = 0;
  std::string s;
  std::vector<Value> arr;
};

using Object = std::map<std::string, Value>;

class Parser {
 public:
  explicit Parser(const std::string& text) : t_(text) {}

  bool parseObject(Object& out) {
    ws();
    if (!eat('{')) return false;
    ws();
    if (eat('}')) return true;
    while (true) {
      std::string key;
      Value v;
      ws();
      if (!str(key)) return false;
      ws();
      if (!eat(':')) return false;
      if (!value(v)) return false;
      out[key] = std::move(v);
      ws();
      if (eat(',')) continue;
      return eat('}');
    }
  }

 private:
  void ws() {
    while (p_ < t_.size() && std::isspace(static_cast<unsigned char>(t_[p_]))) ++p_;
  }
  bool eat(char c) {
    if (p_ < t_.size() && t_[p_] == c) {
      ++p_;
      return true;
    }
    return false;
  }
  bool str(std::string& out) {
    if (!eat('"')) return false;
    while (p_ < t_.size() && t_[p_] != '"') {
      char c = t_[p_++];
      if (c == '\\' && p_ < t_.size()) {
        char e = t_[p_++];
        c = e == 'n' ? '\n' : e == 't' ? '\t' : e;
      }
      out.push_back(c);
    }
    return eat('"');
  }
  bool value(Value& v) {
    ws();
    if (p_ >= t_.size()) return false;
    char c = t_[p_];
    if (c == '"') {
      v.kind = Value::Str;
      return str(v.s);
    }
    if (c == '[') {
      ++p_;
      v.kind = Value::Arr;
      ws();
      if (eat(']')) return true;
      while (true) {
        Value item;
        if (!value(item)) return false;
        v.arr.push_back(std::move(item));
        ws();
        if (eat(',')) continue;
        return eat(']');
      }
    }
    if (t_.compare(p_, 4, "null") == 0) {
      p_ += 4;
      v.kind = Value::Null;
      return true;
    }
    if (t_.compare(p_, 4, "true") == 0) {
      p_ += 4;
      v.kind = Value::Int;
      v.i = 1;
      return true;
    }
    if (t_.compare(p_, 5, "false") == 0) {
      p_ += 5;
      v.kind = Value::Int;
      v.i = 0;
      return true;
    }
    size_t start = p_;
    if (c == '-') ++p_;
    while (p_ < t_.size() && (std::isdigit(static_cast<unsigned char>(t_[p_])) || t_[p_] == '.')) ++p_;
    if (start == p_) return false;
    v.kind = Value::Int;
    v.i = static_cast<int64_t>(std::stod(t_.substr(start, p_ - start)));
    return true;
  }

  const std::string& t_;
  size_t p_ = 0;
};

inline std::string quote(const std::string& s) {
  std::string o = "\"";
  for (char c : s) {
    if (c == '"' || c == '\\') o.push_back('\\');
    if (c == '\n') {
      o += "\\n";
      continue;
    }
    o.push_back(c);
  }
  return o + "\"";
}

}  // namespace minijson
