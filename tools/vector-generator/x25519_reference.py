FIELD_PRIME = 2**255 - 19
CURVE_CONSTANT = 121665
BASE_POINT = bytes([9]) + bytes(31)
KEY_BYTES = 32


def clamped_scalar(scalar_bytes):
    scalar = bytearray(scalar_bytes)
    scalar[0] &= 248
    scalar[31] &= 127
    scalar[31] |= 64
    return int.from_bytes(scalar, "little")


def conditional_swap(swap, first, second):
    return (second, first) if swap else (first, second)


def montgomery_ladder(scalar, u_coordinate):
    x_first, z_first = 1, 0
    x_second, z_second = u_coordinate, 1
    swap = 0
    for bit_position in reversed(range(255)):
        bit = (scalar >> bit_position) & 1
        x_first, x_second = conditional_swap(swap ^ bit, x_first, x_second)
        z_first, z_second = conditional_swap(swap ^ bit, z_first, z_second)
        swap = bit
        sum_x, difference_x = (x_first + z_first) % FIELD_PRIME, (x_first - z_first) % FIELD_PRIME
        sum_y, difference_y = (x_second + z_second) % FIELD_PRIME, (x_second - z_second) % FIELD_PRIME
        cross_difference = difference_y * sum_x % FIELD_PRIME
        cross_sum = sum_y * difference_x % FIELD_PRIME
        x_second = (cross_difference + cross_sum) ** 2 % FIELD_PRIME
        z_second = u_coordinate * (cross_difference - cross_sum) ** 2 % FIELD_PRIME
        square_sum, square_difference = sum_x * sum_x % FIELD_PRIME, difference_x * difference_x % FIELD_PRIME
        difference_of_squares = (square_sum - square_difference) % FIELD_PRIME
        x_first = square_sum * square_difference % FIELD_PRIME
        z_first = difference_of_squares * (square_sum + CURVE_CONSTANT * difference_of_squares) % FIELD_PRIME
    x_first, x_second = conditional_swap(swap, x_first, x_second)
    z_first, z_second = conditional_swap(swap, z_first, z_second)
    return x_first * pow(z_first, FIELD_PRIME - 2, FIELD_PRIME) % FIELD_PRIME


def x25519(scalar_bytes, u_coordinate_bytes):
    u_coordinate = int.from_bytes(u_coordinate_bytes, "little") & ((1 << 255) - 1)
    return montgomery_ladder(clamped_scalar(scalar_bytes), u_coordinate % FIELD_PRIME).to_bytes(KEY_BYTES, "little")


def public_key(private_key):
    return x25519(private_key, BASE_POINT)
