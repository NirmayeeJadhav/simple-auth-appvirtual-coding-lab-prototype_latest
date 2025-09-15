#!/usr/bin/env python3

# Test program to demonstrate input functionality
print("What's your name?")
name = input()
print(f"Hello, {name}!")

print("Enter your age:")
age = input()
print(f"You are {age} years old.")

print("Enter two numbers separated by space:")
numbers = input().split()
a, b = int(numbers[0]), int(numbers[1])
print(f"The sum of {a} and {b} is {a + b}")