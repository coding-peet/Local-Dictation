#pragma once

#include <cstddef>
#include <cstdint>

constexpr std::size_t kUsbMaxLineBytes = 720;

template <typename SerialPort>
constexpr bool queueUsbFrame(SerialPort& port, const std::uint8_t* data, std::size_t length) {
  const std::size_t queued = port.write(data, length);
  // Finish a short CDC write once, without resending bytes the driver queued.
  return queued == length || (queued < length && port.write(data + queued, length - queued) == length - queued);
}

template <typename SerialPort>
constexpr void writeUsbDataFrame(SerialPort& port, const std::uint8_t* data, std::size_t length) {
  if (!queueUsbFrame(port, data, length)) return;

  // Drain even short replies. A separate empty line also ends a burst
  // whose last USB packet was full. Never reissue the command or its reply.
  port.flush();
  port.write(static_cast<std::uint8_t>('\n'));
}
