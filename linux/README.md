# Linux port

Installation, usage, troubleshooting and protocol notes are in the [main README](../README.md).

```sh
makepkg -si                                          # build and install the package
./legion-kbd-rgb daemon                              # run from the checkout
python -m unittest discover -s tests -t .            # run the tests
./legion-kbd-rgb render-osd PREFIX                   # write the UI to PNG files (source checkout only)
```
