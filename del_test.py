#!/usr/bin/python3
import os, sys
sys.path.append("/usr/lib")
import _kipr as k
import time

class Wrapper:
	def __call__(self):
		return Delete()

class Delete:
	def __del__(self):
		k.msleep(100)
		print("delete")

def main():
	print('START')
	wrapper = Wrapper()
	start = time.perf_counter()
	wrapper()
	k.msleep(1000)
	wrapper()
	print (time.perf_counter() - start)
	# while True:
	# 	print('tick')
	# 	k.msleep(100)
	print("Hello, World!")

main()