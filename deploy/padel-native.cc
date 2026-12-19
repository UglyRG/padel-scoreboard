// Raspberry Pi display only. Drop privileges before opening the frame socket.
#include <algorithm>
#include <array>
#include <cerrno>
#include <csignal>
#include <cstdio>
#include <cstring>
#include <memory>
#include <string>
#include <unistd.h>
#ifndef FRAME_TEST
#include "led-matrix.h"
#include <fcntl.h>
#include <grp.h>
#include <pwd.h>
#include <sys/file.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#endif

using Frame = std::array<unsigned char, 1 + 64 * 32>;
// Calibrated wiring exchanges green and blue once, at the physical output.
constexpr unsigned char kColors[][3] = {{0,0,0},{34,255,138},{255,28,135},{255,255,255}};
volatile std::sig_atomic_t stopping = 0;
void stop(int) { stopping = 1; }

// 1 = complete frame, 0 = clean disconnect, -1 = invalid frame or timeout.
int next_frame(int fd, Frame &buf) {
    size_t off = 0;
    while (off < buf.size() && !stopping) {
        ssize_t n = read(fd, buf.data()+off, buf.size()-off);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return n == 0 && off == 0 ? 0 : -1;
        off += n;
    }
    if (stopping) return 0;
    if (buf[0] < 1 || buf[0] > 40 ||
        *std::max_element(buf.begin()+1, buf.end()) >= 4) return -1;
    return 1;
}

#ifndef FRAME_TEST
int display(const char *account, const char *path) {
    using namespace rgb_matrix;
    passwd *pw = getpwnam(account);
    if (!pw || !pw->pw_uid || !pw->pw_gid) return 2;
    const uid_t uid = pw->pw_uid;
    const gid_t gid = pw->pw_gid;
    std::string dir = std::string(pw->pw_dir) + "/ledmatrix";
    int lock = open(dir.c_str(), O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
    if (lock<0 || flock(lock,LOCK_EX|LOCK_NB)) return 7;
    group *gr = getgrnam(account);
    if (!gr || gr->gr_gid != gid) return 2;
    sockaddr_un addr{};
    addr.sun_family = AF_UNIX;
    if (strlen(path) >= sizeof(addr.sun_path)) return 2;
    strcpy(addr.sun_path, path);
    for (int sig : {SIGTERM, SIGINT, SIGHUP}) std::signal(sig, stop);

    RGBMatrix::Options opts;
    opts.rows = 32;
    opts.cols = 64;
    opts.chain_length = opts.parallel = 1;
    opts.hardware_mapping = "regular";
    opts.pwm_bits = 11;
    opts.limit_refresh_rate_hz = 150;
    opts.disable_hardware_pulsing = false;
    opts.brightness = 40;
    RuntimeOptions runtime;
    runtime.gpio_slowdown = 2;
    runtime.drop_privileges = 1;
    runtime.drop_priv_user = runtime.drop_priv_group = account;
    std::unique_ptr<RGBMatrix> matrix(RGBMatrix::CreateFromOptions(opts, runtime));
    if (!matrix || getuid()!=uid || geteuid()!=uid || getgid()!=gid || getegid()!=gid) {
        std::fputs("Matrix or privilege drop failed\n", stderr);
        return 3;
    }
    struct stat st{};
    if (lstat(path, &st) || !S_ISSOCK(st.st_mode) || st.st_uid!=uid || (st.st_mode & 077))
        return 4;
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    timeval timeout{2,0};
    if (fd < 0 || setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) ||
        connect(fd, reinterpret_cast<sockaddr *>(&addr), sizeof(addr))) return 5;

    Frame buf{}, last{};
    auto *back = matrix->CreateFrameCanvas();
    unsigned changes = 0;
    int result;
    while ((result=next_frame(fd,buf)) == 1) {
        if (buf==last) continue;
        if (buf[0]!=last[0]) matrix->SetBrightness(buf[0]);
        for (int i=0; i<2048; ++i) {
            const auto &rgb = kColors[buf[i+1]];
            back->SetPixel(i%64,i/64,rgb[0],rgb[1],rgb[2]);
        }
        back = matrix->SwapOnVSync(back);
        last = buf;
        if (++changes == 1) {
            std::fprintf(stderr,"Native ready, unprivileged, brightness %u, PWM 11, cap 150 Hz\n",unsigned(buf[0]));
            // Acknowledge the first swap only after the driver has dropped privileges.
            if (send(fd, "R", 1, MSG_NOSIGNAL)!=1) { result=-1; break; }
        }
    }
    close(fd);
    matrix->Clear();
    std::fprintf(stderr,"Panel clear requested after %u frame changes\n",changes);
    return result < 0 ? 6 : 0;
}
#endif

int main(int argc, char **argv) {
    if (argc==2 && !strcmp(argv[1],"--check")) {
        Frame f{};
        if (next_frame(STDIN_FILENO,f)!=1) return 1;
        for (size_t i=1;i<f.size();++i)
            if (fwrite(kColors[f[i]],1,3,stdout)!=3) return 1;
        return 0;
    }
#ifndef FRAME_TEST
    if (argc==3 && geteuid()==0) {
        return display(argv[1],argv[2]);
    }
#endif
    return 2;
}
