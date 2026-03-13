from config import Config
from dash.dash import Dash


def main():
    config = Config()
    dash = Dash(config)
    dash.run()


if __name__ == "__main__":
    main()
