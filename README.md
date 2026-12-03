# Project Concept

Pie eye started with an idea: build a food delivery robot similar to the autonomous delivery robots seen around Towson University, but with an additional layer of security through facial recognition.

The original concept was to create a robot capable of autonomously navigating campus while securely storing food in a locked compartment. Due to time and resource constraints, we adapted the design into two separate subsystems: a secure storage compartment (safe) and a remotely controlled robotic drivetrain.

Although autonomous navigation was outside the scope of our final demonstration, the two subsystems allowed us to showcase the core concepts behind the project while creating an interactive technology demonstration for **Tech-X-PO at Towson University on December 3, 2026.**

## How It Works
![Pie eye Workflow](Docs-n-images/pie_eye_workflow.drawio.png)

Pie eye operates through two primary subsystems: a facial recognition-based security system and a remotely controlled robotic vehicle.

### 1. User Authentication
- The Raspberry Pi 5 uses a camera to capture the user's face.
- The facial recognition system checks whether the user is authorized.
- If authentication succeeds, the safe unlocks.
- If authentication fails, the safe remains locked.

### 2. Secure Wi-Fi Access
- After successfully unlocking the safe, the user retrieves the robot's Wi-Fi password from inside the compartment.
- The user connects their phone or computer to the robot's dedicated Wi-Fi hotspot.
- Once connected, the user can access the robot's web-based control dashboard.

### 3. Remote Robot Control
- The user opens the control dashboard through a web browser.
- The dashboard provides controls for robot movement, speed adjustments and telemetry.
- Control commands are transmitted in real time through a WebSocket connection.
- The Arduino UNO Q receives and processes the commands.
- The Adafruit Motor Shield V3 controls the four DC motors, allowing the robot to move.

### Network Configuration

The robot hosts a dedicated Wi-Fi hotspot
that allows users to connect to its control dashboard.

| Service | Port |
|---|---|
| HTTP Dashboard | 8080 |
| WebSocket Server | 8765 |

Dashboard: `http://192.168.50.1:8080/dashboard.html`<br/>
WebSocket: `ws://192.168.50.1:8765`

## Hardware

**Safe & Facial**
- Raspberry Pi 5
- Camera module
- Custom 3D-printed safe enclosure
  - Designed with assistance from Claude
  - 3D-printed using a Bambu Lab A1

**Remote-Controlled Robot:**
- Arduino UNO Q
- Adafruit Motor Shield V3
- Four DC motors
- Six-cell battery holder
- Custom web-based remote control interface
- Dedicated Wi-Fi hotspot for wireless connectivity
- WebSocket-based real-time communication

## Contributors

| Contributor | Contributions |
|---|---|
| [Curtis Crowley](https://www.linkedin.com/in/curtis-crowley-0669012a4/) | Built and developed software for the safe |
| [Edwin Mina Lopez](https://www.linkedin.com/in/edwin-mina-lopez-8971b7454/) | Developed the facial recognition system |
| [Ryan McLaurin](https://www.linkedin.com/in/ryan-mclaurin-689490257/) | Developed software and the web-based control interface for the remote-controlled robot |

## Acknowledgments

A special thank you to the **Towson University Robotics Club** for their support, guidance, and contributions throughout the development of Pie eye.

We also appreciate everyone who helped make this project possible and supported our team's participation in Tech-X-PO at Towson University.

## Project Gallery

![Safe+Car](Docs-n-images/safe+robot-car.png)
![Robot](Docs-n-images/remote-controlled-car.png)
![Safe](Docs-n-images/safe.png)
![Dashboard](Docs-n-images/controller-dashboard.png)