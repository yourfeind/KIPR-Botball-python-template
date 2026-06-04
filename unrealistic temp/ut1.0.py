# Affluent Robot Code System
# Stupid Pylance spell check
mav = 0
set_servo_position =0
analog =10
msleep =0

#!/usr/bin/python3
import os, sys
sys.path.append("/usr/lib")
import _kipr as k

from typing import Protocol
from abc import ABC, abstractmethod

# Basic component classes

class Motor:
    def __init__(self, port: int, speed: int):
        assert port < 5, "Invalid motor port"
        self.port = port
        assert speed <= 1250, "Motor is too fast"
        self.speed = speed
    def set_velocity(self, velocity = 0):
        mav(self.port, self.speed * velocity)

class Servo:
	def __init__(self, port: int):
		self.port = port
	def set_position(self, position = 0):
		set_servo_position(self.port, position)

class Sensor:
	def __init__(self, port: int, threshold: int):
		self.port = port
		self.threshold = threshold
	def is_above_threshold(self):
		return analog(self.port) > self.threshold

# Conditions

class Condition:
    def __init__(self, sensor: Sensor):
        self.sensor = sensor
    def __call__(self):
        return self.sensor.is_above_threshold()

# Extend WheelConfig, keep it generic

class WheelConfig(ABC):
    @abstractmethod
    def coordinate(self, **kwargs):
        pass
    @abstractmethod
    def move(dir: int):
        pass
    def move_time(self, dir: int, time: int):
        self.move(dir)
        msleep(time)
        self.move(0)
    def move_until(self, dir: int, condition: bool):
        while(not condition):
            self.move(dir)
        self.move(0)
    @abstractmethod
    def rotate(self, dir: int):
        pass
    def rotate_time(self, dir: int, time: int):
        self.rotate(dir)
        msleep(time)
        self.rotate(0)
    def rotate_until(self, dir: int, condition: bool):
        while(not condition):
            self.rotate(dir)
        self.rotate(0)

# Coordinates are defined in WheelConfigs
# This makes robot movements customizable as so:
# forward().corrected().for_time(1000)
# there are complications with a singular forward() 
# function, but they're useless so its totally fine

class MotionCoordinate:
    def __init__(self, motors: list[Motor], dirs: list[int]):
        self.units = zip(motors, dirs)

class CorrectedMotionAttribute:
    def __init__(self, left_condition: Condition, right_condition: Condition):
        self.left_condition = left_condition
        self.right_condition = right_condition

class MotionAtrribute

# Actions are created and disposed on use

class MotionAction:
    def __init__(self, coordinate: MotionCoordinate):
        for motor, dir in coordinate.units.items():
            motor.set_velocity(dir)
        return

# Segregate wheel needs by class, like count or correction

# class DoubleWheelConfig(WheelConfig):
#     def __init__(self, 
#                 left: Motor,
#                 right: Motor):
#         self.left = left
#         self.right = right
#     def coordinate(self, dir: int, left: int, right: int):
#         self.left.set_velocity(left * dir)
#         self.right.set_velocity(right * dir)
#     def move(self, dir: int):
#         self.coordinate(dir, 1, 1)

#     def rotate(self, dir: int):
#         self.coordinate(dir, 1, -1) # assume coordinates as right

class WheeConfig:
    def __init__(self, motors: list[Motor], coordinates: list[MotionCoordinate]):
        self.motors = motors
        self.coordinates = coordinates

class DoubleWheelConfig(WheelConfig):
    def __init__(self, 
                left: Motor,
                right: Motor):
        
        self.left = left
        self.right = right
    def coordinate(self, dir: int, left: int, right: int):
        self.left.set_velocity(left * dir)
        self.right.set_velocity(right * dir)
    def move(self, dir: int):
        self.coordinate(dir, 1, 1)

    def rotate(self, dir: int):
        self.coordinate(dir, 1, -1) # assume coordinates as right

class QuadrupleWheelConfig(WheelConfig):
    def __init__(self, *
            front_left: Motor,
            front_right: Motor,
            back_left: Motor,
            back_right: Motor):
        self.front_left = front_left
        self.front_right = front_right
        self.back_left = back_left
        self.back_right = back_right
    def coordinate(self, dir: int, fl: int, fr: int, bl: int, br: int):
        self.front_left.set_velocity(fl * dir)
        self.front_right.set_velocity(fr * dir)
        self.back_right.set_velocity(bl * dir)
        self.back_left.set_velocity(br * dir)
    def move(self, dir: int):
        self.coordinate(dir,
                1, 1,
                1, 1)
    def rotate(self, dir: int):
        self.coordinate(dir,
                1, -1,
                1, -1)

class CorrectingWheelConfig(WheelConfig):
    def __init__(self, *, left_condition: Condition, right_condition: Condition):
        self.left_condition = left_condition
        self.right_condition = right_condition
    def move_corrected(self, dir: int):
        self.move(dir)
        if self.left_condition:
            self.rotate_time(-1, 100)
        elif self.right_condition:
            self.rotate_time(1, 100)
    def move_corrected_until(self, dir: int, condition: bool):
        while (not condition):
            self.move_corrected(dir)

# Make sure to call super when extending those WheelConfigs

# Two wheel Mecanum is pointless

class MecanumWheelConfig(QuadrupleWheelConfig):
    def __init__(self, *args):
        super().__init__(args)
    
    

# Movement logic combining configs

class CorrectingFourWheelConfig(QuadrupleWheelConfig, CorrectingWheelConfig):
    def __init__(self, *, args):
        super().__init__(args)

class CorrectingMecanumWheelConfig(MecanumWheelConfig, CorrectingWheelConfig):
    def __init__(self, *, args):
        super().__init__(args)

# Utlity

left_tape = Sensor(0, 100)
right_tape = Sensor(1, 1000)

sees_left_tape = Condition(left_tape)
sees_right_tape = Condition(right_tape)

# put ur actual declarations here

# class Robot:
#     def __init__(self, 
#             servos = list[type[Motor]],
#             sensors = list[type[Sensor]]):
#     	self.motors = motors
#         self.servos = servos
#         self.sensors = sensors

    
# DECLARATION

    
def main():
    print ("Hello World")

main()
