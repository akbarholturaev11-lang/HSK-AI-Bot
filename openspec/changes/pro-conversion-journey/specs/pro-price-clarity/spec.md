# Spec Delta

## Purpose

A learner who looks at a price can see at once whether the payment repeats, without opening the terms.

## ADDED Requirements

### Requirement: One line says whether the payment repeats

The plans screen SHALL show one line above its main button that matches the payment type of the selected plan. Its colours SHALL stay, a saving SHALL be shown only when it follows from the real prices, and the provider SHALL NOT be named.

#### Scenario: One-time payment

- **WHEN** the selected plan is paid once
- **THEN** the line says «Bir martalik to'lov. O'zi uzaymaydi.» / «Разовая оплата. Автопродления нет.» / «Пардохти якдафъаина. Худкор дароз намешавад.»

#### Scenario: Repeating payment

- **WHEN** the selected plan renews by itself
- **THEN** the line names the next payment date and says that it can be cancelled at any time

#### Scenario: The plan changes

- **WHEN** the learner selects a plan of the other payment type
- **THEN** the line changes with it
