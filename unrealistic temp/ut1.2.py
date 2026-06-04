# Stupid Pylance spell check
def mav(port: int, speed: int):
    pass


def set_servo_position(port: int, pos: int):
    pass


def enable_servo(port: int):
    pass


def analog(port: int) -> int:
    return 0


def msleep(time: int):
    pass


#!/usr/bin/python3
import os, sys

sys.path.append("/usr/lib")
import _kipr as k

# Sorry
from functools import partialmethod

# Basic component classes


# # Enforces basic direction for arguments (doesn't work)
# class Port(int):
#     def __new__(cls, value: int) -> int:
#         if value not in range(4):
#             raise ValueError("invalid port value")
#         return value


class Motor:
    def __init__(self, port: int, speed: int):
        self.port = port
        assert speed <= 1250 and speed >= -1250, "Motor is too fast"
        self.speed = speed

    def set_velocity(self, velocity: int):
        mav(self.port, self.speed * velocity)


class Servo:
    def __init__(self, port: int):
        self.port = port
        enable_servo(self.port)

    def set_position(self, position: int):
        set_servo_position(self.port, position)


class Sensor:
    def __init__(self, port: int, threshold: int):
        self.port = port
        self.threshold = threshold

    def is_above_threshold(self) -> bool:
        return analog(self.port) > self.threshold


# Conditions


class Condition:
    def __init__(self, sensor: Sensor):
        self.sensor = sensor

    def __call__(self):
        return self.sensor.is_above_threshold()


# motion


class WheelConfig:
    def __init__(self, motors: list[Motor], coordinates: list[Coordinate]):
        self.motors = motors
        for coord in coordinates:
            setattr(self, coord.name, partialmethod(self.coordinate, *coord.units))

    def coordinate(self, **kwargs: int):
        values = list(kwargs.values())
        for index, value in enumerate(values):
            self.motors[index].set_velocity(value)
        pass


class Coordinate:
    def __init__(self, name: str, *units: int):
        self.name = name
        self.units = list(units)


# modifiers


class MotionAttribute:
    pass


# base rotobt


class Robot:
    def __init__(
        self, *, wheel_config: WheelConfig, motion_attributes: MotionAttribute
    ):
        self.wheel_config = wheel_config
        self.motion_attributes = motion_attributes


# WHEEL ACTION COORDINATES

DOUBLE_COORDINATES = [
    Coordinate(
        "forward",
        1, 1
    ),
    Coordinate(
        "rotate",
        1, -1
    ),
]

QUADRUPLE_COORDINATES = [
    Coordinate(
        "forward",
        1, 1, 
        1, 1,
    ),
    Coordinate(
        "rotate", 
        1, -1,
        1, -1
    ),
]

MECANUM_COORDINATES = [
    *QUADRUPLE_COORDINATES,
    Coordinate(
        "sideways",
        1, -1,
        -1, 1
    ),
    Coordinate(
        "diagonal",
        1, 0, 
        0, 1
    ),
]

r = Robot(
    wheel_config=WheelConfig(
        motors=[Motor(1, 1000), Motor(1, 1000)], coordinates=DOUBLE_COORDINATES
    ),
    motion_attributes=[],
)

# Motion definition

# class CorrectingWheelConfig(WheelConfig):
#     def __init__(self, *, left_condition: Condition, right_condition: Condition):
#         self.left_condition = left_condition
#         self.right_condition = right_condition
#     def move_corrected(self, dir: int):
#         self.move(dir)
#         if self.left_condition:
#             self.rotate_time(-1, 100)
#         elif self.right_condition:
#             self.rotate_time(1, 100)
#     def move_corrected_until(self, dir: int, condition: bool):
#         while (not condition):
#             self.move_corrected(dir)

# Utlity

left_tape = Sensor(0, 100)
right_tape = Sensor(1, 1000)

sees_left_tape = Condition(left_tape)
sees_right_tape = Condition(right_tape)

# put ur actual declarations here



# DECLARATION


def main():
    print("Hello World")


main()
