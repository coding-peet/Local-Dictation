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
  // The delimiter is a separate CDC write and can also be rejected.
  // Retry only that byte once, so a stalled host cannot trap the loop.
  constexpr std::uint8_t delimiter = '\n';
  if (port.write(delimiter) == 0) port.write(delimiter);
}
