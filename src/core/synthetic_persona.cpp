#include "core/synthetic_persona.hpp"
#include <array>
#include <chrono>

namespace otp::core {

// Common US first names
static const std::array<std::string, 50> FIRST_NAMES = {
    "James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda",
    "David", "Elizabeth", "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica",
    "Thomas", "Sarah", "Christopher", "Karen", "Daniel", "Nancy", "Matthew", "Lisa",
    "Anthony", "Betty", "Mark", "Margaret", "Donald", "Sandra", "Steven", "Dorothy",
    "Paul", "Alice", "Andrew", "Sophia", "Joshua", "Grace", "Kenneth", "Virginia",
    "Brian", "Catherine", "Kevin", "Amy", "George", "Laura", "Timothy", "Sharon"
};

// Common US last names
static const std::array<std::string, 30> LAST_NAMES = {
    "Smith", "Johnson", "Williams", "Brown", "Davis", "Miller", "Wilson", "Moore",
    "Taylor", "Anderson", "Thomas", "Jackson", "White", "Harris", "Martin", "Thompson",
    "Garcia", "Clark", "Lewis", "Robinson", "Walker", "Hall", "Allen", "Young",
    "King", "Wright", "Lopez", "Hill", "Scott", "Green"
};

Persona generate_persona(const std::string& phone, const std::string& country) {
    std::random_device rd;
    std::mt19937 gen(rd());
    std::uniform_int_distribution<size_t> name_idx(0, FIRST_NAMES.size() - 1);
    std::uniform_int_distribution<size_t> last_idx(0, LAST_NAMES.size() - 1);
    
    Persona p;
    p.first_name = FIRST_NAMES[name_idx(gen)];
    p.last_name = LAST_NAMES[last_idx(gen)];
    p.email = generate_email();
    p.phone = phone;
    p.country_code = country;
    return p;
}

std::string generate_email() {
    const std::string chars = "abcdefghijklmnopqrstuvwxyz";
    std::random_device rd;
    std::mt19937 gen(rd());
    std::uniform_int_distribution<int> len(8, 15);
    std::uniform_int_distribution<int> idx(0, chars.length() - 1);
    
    std::string email;
    int l = len(gen);
    for (int i = 0; i < l; ++i) email += chars[idx(gen)];
    email += "@gmail.com";
    return email;
}

std::string generate_first_name() {
    std::random_device rd;
    std::mt19937 gen(rd());
    std::uniform_int_distribution<size_t> idx(0, FIRST_NAMES.size() - 1);
    return FIRST_NAMES[idx(gen)];
}

std::string generate_last_name() {
    std::random_device rd;
    std::mt19937 gen(rd());
    std::uniform_int_distribution<size_t> idx(0, LAST_NAMES.size() - 1);
    return LAST_NAMES[idx(gen)];
}

} // namespace otp::core
