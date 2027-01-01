#include "crc.h"
#include <iostream>
#include <fstream>
#include <string>
#include <sstream>
#include <unordered_set>
#include <cstdint>
#include <charconv>
#include <system_error>
int main(int argc, char **argv) {
    if (argc != 2) { std::cerr << "usage: trace-inspect TRACE.tsv\n"; return 2; }
    std::ifstream f(argv[1]); if (!f) { std::cerr << "cannot read trace\n"; return 2; }
    std::string line; long previous=0; unsigned events=0, corrupt=0, duplicates=0,effects=0;
    std::unordered_set<std::string> keys;
    while (std::getline(f,line)) {
        ++events;
        auto p=line.rfind('\t');
        if (p==std::string::npos) { ++corrupt; continue; }
        auto prefix=line.substr(0,p), digest=line.substr(p+1);
        uint32_t expected=0;
        auto parsed=std::from_chars(digest.data(),digest.data()+digest.size(),expected,16);
        if (digest.size()!=8 || parsed.ec!=std::errc{} || parsed.ptr!=digest.data()+digest.size()
            || expected!=relay_crc32(reinterpret_cast<const unsigned char*>(prefix.data()),prefix.size())) { ++corrupt; continue; }
        std::istringstream stream(prefix); std::string seq, id, kind, payload;
        if (!std::getline(stream,seq,'\t')||!std::getline(stream,id,'\t')||!std::getline(stream,kind,'\t')||!std::getline(stream,payload)||id.empty()||kind.empty()||payload.empty()) { ++corrupt; continue; }
        long n=0; auto r=std::from_chars(seq.data(),seq.data()+seq.size(),n);
        if(r.ec!=std::errc{} || r.ptr!=seq.data()+seq.size() || n!=previous+1) { ++corrupt; continue; }
        previous=n;
        if(kind=="EFFECT") { ++effects; if(!keys.insert(id).second) ++duplicates; }
    }
    std::cout << "{\"events\":" << events << ",\"effects\":" << effects
              << ",\"corrupt\":" << corrupt << ",\"duplicate_effects\":" << duplicates << "}\n";
    return corrupt||duplicates ? 1 : 0;
}
