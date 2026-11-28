#include "tcp_bridge.h"

#include <arpa/inet.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cstdio>
#include <cstring>

TcpBridge::TcpBridge(uint16_t port) : port_(port) {
  listen_fd_ = ::socket(AF_INET, SOCK_STREAM, 0);
  int one = 1;
  ::setsockopt(listen_fd_, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
  sockaddr_in addr{};
  addr.sin_family = AF_INET;
  addr.sin_addr.s_addr = htonl(INADDR_ANY);
  addr.sin_port = htons(port_);
  if (::bind(listen_fd_, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) < 0 ||
      ::listen(listen_fd_, 1) < 0) {
    std::perror("mcu_sim: bridge bind/listen");
    std::exit(1);
  }
  accept_thread_ = std::thread([this] { acceptLoop(); });
  std::printf("[bridge] listening on tcp://0.0.0.0:%u\n", port_);
}

TcpBridge::~TcpBridge() {
  stop_ = true;
  ::shutdown(listen_fd_, SHUT_RDWR);
  ::close(listen_fd_);
  int fd = client_fd_.exchange(-1);
  if (fd >= 0) ::close(fd);
  if (accept_thread_.joinable()) accept_thread_.join();
}

void TcpBridge::acceptLoop() {
  while (!stop_) {
    int fd = ::accept(listen_fd_, nullptr, nullptr);
    if (fd < 0) continue;
    int one = 1;
    ::setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one));
    int old = client_fd_.exchange(fd);
    if (old >= 0) ::close(old);  // newest client wins (app restarted)
    std::printf("[bridge] Linux side connected\n");
    std::thread([this, fd] { readLoop(fd); }).detach();
  }
}

void TcpBridge::readLoop(int fd) {
  std::string buf;
  char chunk[4096];
  while (!stop_) {
    ssize_t n = ::recv(fd, chunk, sizeof(chunk), 0);
    if (n <= 0) break;
    buf.append(chunk, static_cast<size_t>(n));
    size_t pos;
    while ((pos = buf.find('\n')) != std::string::npos) {
      std::string line = buf.substr(0, pos);
      buf.erase(0, pos + 1);
      if (line.empty()) continue;
      std::lock_guard<std::mutex> lk(inbox_mu_);
      inbox_.push_back(std::move(line));
    }
  }
  int expected = fd;
  if (client_fd_.compare_exchange_strong(expected, -1)) {
    ::close(fd);
    std::printf("[bridge] Linux side disconnected\n");
  }
}

void TcpBridge::sendLine(const std::string& line) {
  int fd = client_fd_.load();
  if (fd < 0) return;  // dropped, like the real Bridge without a router
  std::lock_guard<std::mutex> lk(send_mu_);
  std::string data = line + "\n";
  const char* p = data.data();
  size_t left = data.size();
  while (left > 0) {
    ssize_t n = ::send(fd, p, left, MSG_NOSIGNAL);
    if (n <= 0) return;
    p += n;
    left -= static_cast<size_t>(n);
  }
}

void TcpBridge::notify(const std::string& method, const std::vector<int64_t>& params) {
  std::string line = "{\"type\": \"notify\", \"method\": " + minijson::quote(method) + ", \"params\": [";
  for (size_t i = 0; i < params.size(); ++i) {
    if (i) line += ", ";
    line += std::to_string(params[i]);
  }
  sendLine(line + "]}");
}

void TcpBridge::poll() {
  std::deque<std::string> batch;
  {
    std::lock_guard<std::mutex> lk(inbox_mu_);
    batch.swap(inbox_);
  }
  for (const std::string& line : batch) {
    minijson::Object msg;
    if (!minijson::Parser(line).parseObject(msg)) {
      std::fprintf(stderr, "[bridge] bad message: %s\n", line.c_str());
      continue;
    }
    const std::string type = msg["type"].s;
    const std::string method = msg["method"].s;
    auto it = handlers_.find(method);
    std::string result = "null", error = "null";
    if (it == handlers_.end()) {
      error = minijson::quote("method " + method + " not provided");
    } else {
      result = it->second(msg["params"].arr);
    }
    if (type == "call") {
      sendLine("{\"type\": \"result\", \"id\": " + std::to_string(msg["id"].i) +
               ", \"result\": " + result + ", \"error\": " + error + "}");
    }
  }
}
