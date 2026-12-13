# Timing the reply: detecting relayed unlock requests at the door

## 1 Introduction

Many door locks now open when the owner's phone comes near. The lock and the phone talk over Bluetooth Low Energy, a short-range radio, and the lock treats a successful exchange as proof that the phone is at the door. That inference can be broken by a relay attack. In a relay attack two attackers work together: one stands near the door, the other near the owner's phone, and they forward every radio message between the lock and the phone over a link of their own. The lock and the phone each receive correct messages and conclude that the other is close.

A relay attack cannot be stopped by stronger cryptography, because the attackers do not read or change any message; they only carry it. What a relay cannot avoid is delay. Each forwarded message has to be received, carried over the attackers' link and sent again, and each step takes time. A lock that could measure how long the phone takes to answer would therefore see the relay. This paper asks whether an ordinary lock can make that measurement with the radio chip it already has.

We present Doorstep, a change to the lock's firmware that measures the answer time of each unlock attempt and refuses attempts that are too slow. It needs no new hardware in the lock and no change to the phone.

## 2 Background

An unlock attempt is a short exchange. The lock sends a fresh random number, the challenge, and the phone returns a code computed from the challenge and a secret that the two share; we call this message the reply. Bluetooth Low Energy does not let the two radios transmit whenever they like. It divides time into connection events: brief moments, 30 milliseconds apart in a typical lock, at which both radios wake up, exchange their pending messages and go back to sleep. When a radio has received a message, the standard fixes the pause before it sends the answer at 150 microseconds; this pause is known as the inter-frame space.

This schedule is the reason why today's locks cannot notice a relay. The lock's application software is told only in which connection event the reply arrived, not when within it. A relay built from two ordinary radios adds a few hundred microseconds, far less than the gap between two connection events, so the reply still arrives in the event in which the lock expects it.

## 3 Design

Doorstep takes its measurement below the application, in the radio controller, the part of the radio chip that sends and receives the individual bits and that has a hardware counter running at 16 MHz. It records the counter when the last bit of the challenge leaves the antenna and again when the first bit of the reply arrives. From the difference it subtracts the inter-frame space, because that pause is required by the standard and says nothing about distance. We call what remains the excess delay: the part of the answer time that the protocol does not explain. For a phone at the door the excess delay is close to zero, since radio waves cross a few meters in a few nanoseconds.

A single measurement of the excess delay is not reliable. The phone's clock and the lock's clock tick at slightly different rates, and other radio traffic can hold a reply back. Doorstep therefore repeats the exchange eight times within one unlock attempt, each time with a new challenge, and keeps the median of the eight values. The median ignores one or two disturbed exchanges, which an average would not.

Doorstep opens the door only if the median excess delay stays under a fixed bound. We call this bound the acceptance limit and set it to 2 microseconds. Phones differ in how promptly their radio chips answer, and a slow chip could exceed the bound without any relay. When a phone is first paired with the lock, Doorstep therefore measures that phone's median excess delay while the owner holds it at the door, and stores the value as the phone's pairing offset. At every later attempt it subtracts the stored value before comparing with the bound.

## 4 Evaluation

We installed Doorstep on three lock models and tested it with six phones. Genuine attempts were made by a person holding the phone within one meter of the door. Relayed attempts were made with the phone 40 meters away, through one of two relays that we built. The radio relay receives each message with one radio and sends it again with a second. The cable relay carries the radio signal itself through 30 meters of coaxial cable with an amplifier at each end, and decodes nothing. Each relay was used for 1,200 attempts.

The radio relay never came close to passing. Its attempts showed a median excess delay of at least 380 microseconds, about two hundred times the acceptance limit, and Doorstep refused all 1,200 of them.

The cable relay is the harder case, because a signal moves through cable almost as fast as through air. Thirty meters of cable and two amplifiers added a median of 2.3 microseconds. Doorstep refused 1,164 of the 1,200 cable attempts, or 97%, and let 36 through. In the attempts that it let through, the measured delay fell just under the bound, by less than 0.2 microseconds each time.

Refusing the owner is the cost of a strict bound. In 3,600 genuine attempts Doorstep refused 9, or 0.25%. Without the pairing offset the number would have been 212.

## 5 Limitations

Doorstep does not stop every relay. The 36 cable attempts that passed show that an attacker with good analog equipment and a short cable can stay under the bound. Doorstep therefore limits how far away the phone can be, to a few tens of meters of cable, and does not prove that the phone is at the door.
