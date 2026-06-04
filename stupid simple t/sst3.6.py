#!/usr/bin/python3
import os, sys
sys.path.append("/usr/lib")
import _kipr as k

from abc import ABC, abstractmethod
from functools import wraps
from dataclasses import dataclass
from typing import Callable, Self, Sequence
from enum import global_enum, Enum
import time

"""
Current Upgrades (?)

simpler syntax: action(dir,condition)
> named direction: forward, backward, right, left
> custom speed like forward and forward_at(0.5)
> time as condition: ..._for_time(1000) => condition()

supports all robot types: 2, 4, or mecanum wheels (at the cost of intuitivity)
> 2-axis pivot (horizontal/vertical)

better debug => dispatcher.queue_all()
> better match case with named constants
> named parts => "stanzas"
> logs runtime duration
> stanzas have @run_at(speed) flag to customize run behavior

other misc changes (servo methods)

to do

make base code a little more intutitive (hard)

"""

global_speed = 1.0

type Stanza = Callable[[], None]
type Condition = Callable[[], bool] # function with no args and returns bool
type Coordinate = Tuple[int | float]


# stanza decorator (see more below)
def run_at(*, speed: float):
    assert 0 < speed < 1.5, ValueError("impossible speed bub")
    def stanza_decorator(stanza_func: Stanza):
        @wraps
        def wrapper():
            old_global_speed = global_speed
            global_speed = speed
            stanza_func()
            global_speed = old_global_speed
        return wrapper
    return stanza_decorator


class Dispatcher:
    speed: float = 1.0

    stanzas: list[Stanza] = []
    queue: list[Stanza] = []

    def discover_stanzas(self) -> Self:
        for name, method in globals().items():
            if name.startswith("stanza_"):
                self.stanzas.append(method)
        print(f"discovered {len(self.stanzas)} stanzas in total")
        return self

    def queue_add(self, stanza: Stanza) -> Self:
        self.queue.append(stanza)
        return self

    def queue_all(self) -> Self:
        self.queue.extend(self.stanzas)
        print(f"added all {len(self.stanzas)} stanzas to queue")
        return self

    def starting_from(self, anchor: Stanza) -> Self:
        del self.stanzas[:self.stanzas.index(stanza)] # all before (start:stop slicing)
        return self

    def ending_on(self, anchor: Stanza) -> Self:
        del self.stanzas[self.stanzas.index(stanza) + 1]
        return self   

    def except_stanza(self, *exceptions: Stanza) -> Self:
        for exception in list(exceptions):
            self.queue.remove(exception)
        return self

    def dispatch(self, *, speed: float):
        self.speed = speed

        get_time = lambda: time.perf_counter()

        d_start_time = get_time()
        for index, stanza in enumerate(self.queue):
            print(f'ran stanza {index}, "{stanza.__name__}" ', end="")

            s_start_time = get_time()
            run_at(self.speed)(stanza)
            s_runtime = get_time() - s_start_time

            print(f"and finished in {s_runtime:0.2f} seconds")
        d_runtime = get_time() - d_start_time

        print(
            f"dispatcher finished all {len(self.queue)} stanzas "
            f"in {d_runtime:0.2f} seconds"
        )


# NOT frivolous I () => new Promise()

custom_speed = lambda speed: speed

# Just for class comparison
class Direction(Enum):
    pass


@global_enum
class Horizontal(Direction):  # ur supposed to uppercase consts but idc
    forward = lambda: 1
    forward_at = lambda speed: custom_speed(speed)
    backward = lambda: -1
    backward_at = lambda speed: custom_speed(-speed)


@global_enum
class Vertical(Direction):
    right = lambda: 1
    right_at = lambda speed: custom_speed(speed)
    left = lambda: -1
    left_at = lambda speed: custom_speed(-speed)

# PHYSICAL COMPONENTS------------------------------

@dataclass
class Component:
    port: int


@dataclass
class Motor(Component):
    speed: int

    def __post_init__(self):
        assert 0 <= self.port <= 3, ValueError("invalid motor port")

    def set_velocity(self, velocity: float = 1.0):
        k.mav(self.port, int(self.speed * velocity * global_speed))


@dataclass
class Servo(Component):

    def __post_init__(self):
        assert 0 <= self.port <= 3, ValueError("invalid servo port") 
        k.enable_servo(self.port)

    def get_position(self) -> int:
        return k.get_servo_position(self.port)

    def set_position(self, position: int = 0):
        k.set_servo_position(self.port, max(0, min(position, 2048)))
    
    def step(self, change: int):
        self.set_position(self.get_position() + change)


@dataclass
class Sensor(Component):
    threshold: int

    def __post_init__(self):
        assert 0 <= self.port <= 3, ValueError("invalid sensor port")

    def is_above_threshold(self) -> bool:
        return k.analog(self.port) > self.threshold


# leverage the OOP
class WheelConfig(ABC):
    wheels: int = 2

    def __init__(self, *motors: Motor):
        assert (
            len(motors) == self.wheels
        ), f"expected {self.wheels} motors not {len(motors)}"
        self.motors = motors

    def coordinate(self, scale: float, units: Coordinate):
        for index, motor in enumerate(self.motors):
            motor.set_velocity(units[index] * scale)


class DoubleWheelConfig(WheelConfig):
    wheels = 2

    move_vert = (1, 1)

    turn = (1, -1)


class QuadrupleWheelCondig(WheelConfig):
    wheels = 4

    move_vert = (
        1, 1,
        1, 1,
    )

    turn = (
        1, -1,
        1, -1,
    )

    pivot_left = (
        0, 1,
        0, 1,
    )

    pivot_right = (
        1, 0, 
        1, 0,
    )


# theoretically inherits pivot attributes
class MecanumWheelConfig(QuadrupleWheelCondig):
    wheels = 4

    move_hori = (
        1, -1,
        -1, 1,
    )

    diagonal_left = (
        0, 1,
        1, 0
    )

    diagonal_right = (
        1, 0,
        0, 1
    )

# CONDITIONS ------------------------------------------


def until(condition: Condition) -> Condition:
    return lambda: not condition()


# returns a function that can be evaluated simply in a while loop
def for_time(duration) -> Condition:
    end_time = time.perf_counter() + (duration * global_speed) / 1000
    return lambda: time.perf_counter() < end_time  # true when under time


once = lambda: False


def wait(time: int):
    k.msleep(time / global_speed) # 0.5 = half speed so double time


# specs !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!

# format them how you the wheels when facing parallel to le robot
wheel_config = MecanumWheelConfig(
    Motor(0, 1000), Motor(1, 1000),
    Motor(2, 1000), Motor(3, 1000)
)

light_sensor = Sensor(3, 2000)

sees_light = lambda: light_sensor.is_above_threshold()

left_tape = Sensor(0, 4000)
right_tape = Sensor(1, 4000)

sees_left_tape =  lambda: not left_tape.is_above_threshold()
sees_right_tape = lambda: not right_tape.is_above_threshold()

sees_tape =       lambda: sees_left_tape() or sees_right_tape()
sees_both_tape =  lambda: sees_left_tape() and sees_right_tape()
sees_no_tape =    lambda: not sees_tape()

# put declartion ^^^^!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!

# its for spellcheck... 
type SingleAxisAction = Callable[[Direction, Condition], None]
type DoubleAxisAction = Callable[[Vertical, Horizontal, Condition], None]


def expose_function(coordinate: Coordinate) -> SingleAxisAction:
    def action_wrapper(dir: Direction, condition: Condition = once):
        while True:  # runs at least once if no condition
            wheel_config.coordinate(dir.value(), coordinate)
            if not condition():
                break

    return action_wrapper


move_vert = expose_function(wheel_config.move_vert)
move_hori = expose_function(wheel_config.move_hori)

move: SingleAxisAction
diagonal: DoubleAxisAction

if type(wheel_config) is MecanumWheelConfig:

    def combined_move(dir: Direction, condition: Condition = once):
        match dir:
            case Vertical():
                move_vert(dir, condition)
            case Horizontal():
                move_hori(dir, condition)

    move = combined_move

    diagonal_left = expose_function(wheel_config.diagonal_left)
    diagonal_right = expose_function(wheel_config.diagonal_right)

    def combined_diagonal(vert: Vertical, hori: Horizontal, condition: Condition=once):
        if hori.value() < 0:
            diagonal_left(vert, condition)
        elif hori.value() > 0:
            diagonal_right(vert, condition)

    diagonal = combined_diagonal

    # i could combine move into 8-direction but like
else:
    move = move_vert


turn = expose_function(wheel_config.turn)

pivot_left = expose_function(wheel_config.pivot_left)
pivot_right = expose_function(wheel_config.pivot_right)


def pivot(vert: Vertical, hori: Horizontal, condition: Condition):
    if hori.value() < 0:
        pivot_left(vert, condition)
    elif hori.value() > 0:
        pivot_right(vert, condition)


def move_corrected(dir: Direction, condition: Condition):
    while True:
        move(dir)

        if sees_left_tape():
            turn(left, for_time(200))
        if sees_right_tape():
            turn(right, for_time(200))

        if not condition():
            break


def main():
    COMPETITION = 0
    PROTOTYPE = 1
    DEBUG = 2

    d = Dispatcher().discover_stanzas()
    match DEBUG+0:

        case COMPETITION: d.queue_all().starting_from(stanza_competition_setup)
        case PROTOTYPE:   d.queue_all().except_stanza(stanza_debug, stanza_competition_setup)
        case DEBUG+0:     d.queue_all().starting_from(stanza_efjwowejfopnvreeaaaadddsasc)
        case DEBUG+1:     d.queue_add(stanza_competition_setup)
        case DEBUG+2:     move(forward, until_sees_both_tape)
        case DEBUG+3:     d.queue_all()

        case _: raise ValueError("Dispatcher: invalid case (use the CONSTANTS)")
    
    d.dispatch(global_speed=1.0) # more settings are be possible if needed


# has to be explicitly starting withg "stanza" so this hides discovery from Dispatcher
@run_at(speed=0.5) # flag temporarily overrides Dispatch behavior just for this stanza
def examples():
    # Base actions run immediately if no condition is given
    move(forward)
    move(right) # Mecanum handles both axis
    # Speed can be controlled by adding _at(float)
    turn(left_at(0.75))
    # Conditions are always placed at the end
    pivot(forward_at(0.5), right, until(sees_no_tape))

    wait(1000)


def stanza_debug():
    move(forward, for_time(1000))
    # move(forward, until(sees_tape))
    # turn(left, until(sees_right_tape))
    pass


def stanza_competition_setup():
    pass


def stanza_efjwowejfopnvreeaaaadddsasc():
    pass


main()
