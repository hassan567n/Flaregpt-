#include <iostream>
#include <sstream>
#include <string>

int main(int argc, char* argv[]) {
    std::string input = (argc > 1) ? argv[1] : "";
    std::istringstream iss(input);
    std::string word;
    int words = 0;
    while (iss >> word) {
        words++;
    }
    std::cout << "chars=" << input.size() << ", words=" << words;
    return 0;
}
