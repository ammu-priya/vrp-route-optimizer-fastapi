"""Public sample data: approximate Bengaluru neighbourhood coordinates.

Coordinates are rounded and illustrative. They are not real delivery
addresses and are safe to publish.
"""

from app.schemas import Depot, Stop

SAMPLE_DEPOT = Depot(name="Koramangala hub", lat=12.9352, lng=77.6245)

SAMPLE_STOPS: list[Stop] = [
    Stop(id="S1", name="Indiranagar", lat=12.9784, lng=77.6408, demand=2),
    Stop(id="S2", name="Whitefield", lat=12.9698, lng=77.7500, demand=3),
    Stop(id="S3", name="Jayanagar", lat=12.9308, lng=77.5838, demand=1),
    Stop(id="S4", name="HSR Layout", lat=12.9116, lng=77.6474, demand=2),
    Stop(id="S5", name="Electronic City", lat=12.8456, lng=77.6603, demand=4),
    Stop(id="S6", name="Malleshwaram", lat=13.0031, lng=77.5643, demand=2),
    Stop(id="S7", name="Hebbal", lat=13.0358, lng=77.5970, demand=3),
    Stop(id="S8", name="JP Nagar", lat=12.9063, lng=77.5857, demand=1),
    Stop(id="S9", name="Marathahalli", lat=12.9591, lng=77.6974, demand=2),
    Stop(id="S10", name="Yelahanka", lat=13.1007, lng=77.5963, demand=3),
]

SAMPLE_VEHICLES = 3
SAMPLE_CAPACITY = 10
