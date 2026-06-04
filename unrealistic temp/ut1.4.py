# pylance spell check
def mav(port: int, speed: int):pass
def set_servo_position(port: int, pos: int):pass
def enable_servo(port: int):pass
def analog(port: int) -> int:return 0
def msleep(time: int):pass

#!/usr/bin/python3
import os, sys

sys.path.append("/usr/lib")
import _kipr as k

from enum import Enum, auto
from abc import ABC, abstractmethod

from typing import Callable
from dataclasses import dataclass
import copy

import threading
import queue

# ONLY NEEDED FOR PYLANCE
from typing import TYPE_CHECKING

# Basic component classes
# Deciding whether to implement data validation or too keep it light

@dataclass
class Component:
    port: int

@dataclass
class Motor(Component):
    speed: int

    def set_direction(self, dir: int):
        mav(self.port, self.speed * dir)

@dataclass
class Servo(Component):
    def set_position(self, position: int):
        set_servo_position(self.port, position)

@dataclass
class Sensor(Component):
    threshold: int

    def is_above_threshold(self) -> bool:
        return analog(self.port) > self.threshold


# boilerplate stuff basically

# Global keywords
class Direction(Enum):
    FORWARD = auto()
    BACKWARD = auto()
    LEFT = auto()
    RIGHT = auto()

globals().update(Direction.__members__)

# ONLY NEEDED FOR PYLANCE
if TYPE_CHECKING:
    FORWARD = 1
    BACKWARD = 1
    LEFT = 2
    RIGHT = 3


class Coordinate:
    def __init__(self, positive: int, negative: int, *units: int):
        self.positive = positive
        self.negative = negative
        self.units = list(units)


class Appendage(ABC):
    @abstractmethod
    def execute(self):
        pass


class ActionAppendage(Appendage):
    def __init__(self, motors: list[Motor], coordinate: list[int]):
        self.motors = motors
        self.coordinate = coordinate
    def execute(self):
        for index, motor in enumerate(self.motors):
            motor.set_direction(self.coordinate[index])


class LifecycleAppendage(Appendage):
    def __init__(self, )


class Condition


commands = queue.Queue()

def command_thread():
    # retrieval phase to get instructions
    appendages : list[Appendage] = []
    for i in range(25):
        try:
            cmd = commands.get_nowait()
            print("received command: ", cmd)
            appendages.append(cmd) # this is a coincidence
        except queue.Empty:
            pass
        msleep(1)
    cycle = 0
    live = 1
    while live :
        for appendage in appendages:
            appendage.execute()
        cycle += 1
        msleep(1)


class Command:
    motors: list[Motor]
    coordinates: dict[int, list[int]]
    thread: list[Appendage]

    def __call__(self, dir: int) -> Command:
        commands.put(ActionAppendage(self.motors, self.coordinates[dir]))
        threading.Thread(target=command_thread).start()
        return self

    def populate(self, coord: Coordinate):
        self.coordinates[coord.positive] = coord.units
        self.coordinates[coord.negative] = [x * -1 for x in coord.units]

    def corrected(self) -> Command:
        return self

    def until(self, condition: Callable[[], bool]) -> Command:

        return self

    def for_time(self, time: int) -> Command:
        commands.put()
        return self

    def runs_shorter_than(self, time: int) -> bool:
        return False
    
    # pls work (this omits ending method supposedly)
    def __str__(self):
        return ''


class CommandConfig:
    def __init__(self, command: Command, *coordinates: Coordinate):
        self.command = command
        for coord in list(coordinates):
            self.command.populate(coord)
    def register_motors(self, motors: list[Motor]):
        self.command.motors = motors


class WheelConfig:
    def __init__(self, wheels: int, *configs: CommandConfig):
        self.wheels = wheels
        self.configs = list(configs)

    def extend(self, *configs: CommandConfig) -> WheelConfig:
        self_copy = copy.deepcopy(self)
        self_copy.configs.extend(configs)
        return self_copy

    def register_motors(self, *motors: Motor):
        assert len(motors) == self.wheels
        for config in list(self.configs):
            config.register_motors(list(motors))


# define commands 

move = Command()
rotate = Command()
# pivot, idk 

# ridiculously overcomplicated command system

DOUBLE_WHEEL_CONFIG = WheelConfig(2,
    CommandConfig(
        move,
        Coordinate(
            FORWARD, BACKWARD,
            1, 1
        )
    ),
    CommandConfig(
        rotate,
        Coordinate(
            RIGHT, LEFT,
            1, -1
        )
    )
)

QUADRUPLE_WHEEL_CONFIG = WheelConfig(4,
    CommandConfig(
        move,
        Coordinate(
            FORWARD, BACKWARD,
            1, 1,
            1, 1,
        )
    ),
    CommandConfig(
        rotate,
        Coordinate(
            RIGHT, LEFT,
            1, -1,
            1, -1
        )
    ),
)

MECANUM_WHEEL_CONFIG = QUADRUPLE_WHEEL_CONFIG.extend(
    CommandConfig(
        move,
        Coordinate(
            RIGHT, LEFT,
            1, -1,
            -1, 1
        )
    )
)


def main():
    # register commands?
    QUADRUPLE_WHEEL_CONFIG.register_motors(
        Motor(0, 1000), Motor(1, 1000),
        Motor(2, 1000), Motor(3, 1000)
    )

    left_tape = Sensor(0, 1000)
    right_tape = Sensor(1, 1000)

    # wrapper to pass function into arg (so neat)
    sees_left_tape = lambda: left_tape.is_above_threshold()
    sees_right_tape = lambda: right_tape.is_above_threshold()
    sees_tape = lambda: sees_left_tape() or sees_right_tape()
    sees_both_tape = lambda: sees_left_tape() and sees_right_tape()

    # functioin composition!!! (or method chaining)

    # Goal is to be able to run these:
    # maintain sanity by following a set order:
    # action, modifier, ending
    move(FORWARD)
    rotate(LEFT).until(sees_right_tape)
    move(FORWARD).for_time(1000)
    move(BACKWARD).corrected()
    move(BACKWARD).corrected().until(sees_left_tape)
    move(BACKWARD).corrected().for_time(1000)
    move(BACKWARD).for_time(1000).corrected()
    # Time can act as a guard
    move(LEFT).corrected().until(sees_both_tape).for_time(3000)
    # Bonus function which may be useful
    if move(LEFT).corrected().until(sees_tape).runs_shorter_than(1000):
        pass
    print("Hello World")


main()
