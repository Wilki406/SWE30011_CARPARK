# SWE30011_CARPARK
A Smart Carpark IOT Solution


Automated systems are an increasingly important part of a modern society, in which control systems
globally are increasingly controlled or integrated with some level of Internet of Things (IOT) Technology.
In the domain of Parking operations, automated parking and access control systems are also increasingly
integrating smart technology to increase the efficiency of parking for motor uses and the effectiveness of
safely storing and securing such property. The traditional barriers of expensive ready sold systems
unfortunately reduce the readiness of companies to jump on board with state of the art IOT systems in the
domain of parking operation, however, by combing low cost sensor, microcontrollers and edge computing
such as simple low compute web servers, its possible to build a automated system that will monitor
conditions multiple sites, automate gate control and provide analytical metrics and visibility utilizing a
web dashboard.

This project explores a fully functional smart parking system, that utilizes an Arduino Microcontroller for
the physical layer, a Python-based edge server running on a local onsite machine and Flask web server
dashboard as a user interface. The system would encompass a prototype of a singular parking bay with its
own boom gate, as a micro servo, vehicle detection utilizing an ultrasonic distance sensor, an analog light
sensor detecting whether to turn on LED lighting in the premises and LEDs to indicate parking bay
availability. Furthermore, all sensor readings are logged to a local SQLite Database used for monitoring
analytics live on the UI web server.

The above forementioned system consists of three layers or computing architecture this being a Physical
layer built up of an Arduino Nano microcontroller, and Edge layer running a python script which
integrates an SQLite database on a local device, and a UI layer running through a web browser on the
local device.

The Arduino system continuously records its state and reads data from its sensors and transmits over the
serial port connection to the edge device. The edge server then passes the incoming data into functions
while running simple conditional rules and stores readings in a local SQLite Database, the Edge device
also hosts a web application dashboard that displays all data and has buttons to interact with the physical
layer device from the UI, this being accomplished using Flask, an lightweight web framework for python
that allows for quick building of web applications and APIs [1]. The relevant SQLite database tables
would then be hosted on the live flask webserver thus being hosted on a webserver service and also
locally in the database on the edge device server.

The system overall will be build with 2 levels of compute, the physical layer and the edge layer, these will
have a serial communication between each other for the overall control of the system and for storing data
such as events and data collected from physical sensors.

Firstly, the physical layer will utilize the Arduino Nano microcontroller for its seamless integration with
physical systems especially as it can be placed on a breadboard, it for all purposes of this project has
rather the same capabilities as its larger sibling the Arduino Uno, however because of the Uno’s large size
and not much increased ability, the Nano is a more appropriate device to use on-mass in an industrial
setting, as if this project was deployed onsite to a real car park. The physical diagram can be seen below.
Secondly, the edge layer will be responsible for the Database and UI,
as well as having limited control from the UI to control the servo gate
on the physical layer. It will also have conditional rules and analytics.
It will do this by utilizing the Python Package Flask which as stated
before was used for the creation of the website UI utilizing python [5].
The UI allows for remote opening and closing of the parking
boom gate (micro servo). For conditional rules my python script
has a run_analytics() function triggered at specific states such
as car approaching and, low light detected, it then sends a notification
that is displayed in the event logs in the UI and printed to the terminal
on the edge device. For the database SQLite has been used, multiple
tables including analytic alerts, gate events, sensor readings. All
these were implemented incorporating the three-normalization form
requirements of the database creation process.
