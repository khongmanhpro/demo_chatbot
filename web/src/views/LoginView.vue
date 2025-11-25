<template>
  <div class="login-view" :class="{ 'has-alert': serverStatus === 'error' }">
    <!-- Nhắc nhở trạng thái dịch vụ -->
    <div v-if="serverStatus === 'error'" class="server-status-alert">
      <div class="alert-content">
        <exclamation-circle-outlined class="alert-icon" />
        <div class="alert-text">
          <div class="alert-title">Kết nối máy chủ thất bại</div>
          <div class="alert-message">{{ serverError }}</div>
        </div>
        <a-button type="link" size="small" @click="checkServerHealth" :loading="healthChecking">
          Thử lại
        </a-button>
      </div>
    </div>

    <div class="login-top-action">
      <a-button type="text" size="small" class="back-home-btn" @click="goHome">
        Về trang chủ
      </a-button>
    </div>

    <div class="login-layout">
      <!-- Khu vực hình ảnh bên trái -->
      <div class="login-image-section">
        <img :src="loginBgImage" alt="Nền đăng nhập" class="login-bg-image" />
        <div class="image-overlay">
          <div class="brand-info">
             <h1 class="brand-title">{{ brandName }}</h1>
             <p class="brand-subtitle">{{ brandSubtitle }}</p>
             <p class="brand-description">{{ brandDescription }}</p>
           </div>
          <div class="brand-copyright">
            <p>{{ infoStore.footer?.copyright || 'Yuxi-Know' }}. {{ infoStore.branding?.copyright || 'Bản quyền thuộc về' }}</p>
          </div>
        </div>
      </div>

      <!-- Khu vực form đăng nhập bên phải -->
      <div class="login-form-section">
        <div class="login-container">
          <header class="login-header">
            <p class="login-title">Chào mừng đăng nhập</p>
            <h1 class="login-brand">{{ brandName }}</h1>
            <p v-if="!isFirstRun && brandSubtitle" class="login-subtitle">{{ brandSubtitle }}</p>
          </header>

          <div class="login-content" :class="{ 'is-initializing': isFirstRun }">
            <!-- Form khởi tạo quản trị viên -->
            <div v-if="isFirstRun" class="login-form login-form--init">
              <h2>Khởi tạo hệ thống, vui lòng tạo quản trị viên cấp cao</h2>
              <a-form
                :model="adminForm"
                @finish="handleInitialize"
                layout="vertical"
              >
                <a-form-item
                  label="ID Người dùng"
                  name="user_id"
                  :rules="[
                    { required: true, message: 'Vui lòng nhập ID người dùng' },
                    {
                      pattern: /^[a-zA-Z0-9_]+$/,
                      message: 'ID người dùng chỉ được chứa chữ cái, số và gạch dưới'
                    },
                    {
                      min: 3,
                      max: 20,
                      message: 'Độ dài ID người dùng phải từ 3-20 ký tự'
                    }
                  ]"
                >
                  <a-input
                    v-model:value="adminForm.user_id"
                    placeholder="Nhập ID người dùng (3-20 ký tự)"
                    :maxlength="20"
                  />
                </a-form-item>

                <a-form-item
                  label="Số điện thoại (Tùy chọn)"
                  name="phone_number"
                  :rules="[
                    {
                      validator: async (rule, value) => {
                        if (!value || value.trim() === '') {
                          return; // 空值允许
                        }
                        const phoneRegex = /^1[3-9]\d{9}$/;
                        if (!phoneRegex.test(value)) {
                          throw new Error('Vui lòng nhập đúng định dạng số điện thoại');
                        }
                      }
                    }
                  ]"
                >
                  <a-input
                    v-model:value="adminForm.phone_number"
                    placeholder="Có thể dùng để đăng nhập, không bắt buộc"
                    :max-length="11"
                  />
                </a-form-item>

                <a-form-item
                  label="Mật khẩu"
                  name="password"
                  :rules="[{ required: true, message: 'Vui lòng nhập mật khẩu' }]"
                >
                  <a-input-password v-model:value="adminForm.password" prefix-icon="lock" />
                </a-form-item>

                <a-form-item
                  label="Xác nhận mật khẩu"
                  name="confirmPassword"
                  :rules="[
                    { required: true, message: 'Vui lòng xác nhận mật khẩu' },
                    { validator: validateConfirmPassword }
                  ]"
                >
                  <a-input-password v-model:value="adminForm.confirmPassword" prefix-icon="lock" />
                </a-form-item>

                <a-form-item>
                  <a-button type="primary" html-type="submit" :loading="loading" block>Tạo tài khoản quản trị viên</a-button>
                </a-form-item>
              </a-form>
            </div>

            <!-- Form đăng nhập -->
            <div v-else class="login-form">
              <a-form
                :model="loginForm"
                @finish="handleLogin"
                layout="vertical"
              >
                <a-form-item
                  label="Tài khoản đăng nhập"
                  name="loginId"
                  :rules="[{ required: true, message: 'Vui lòng nhập ID người dùng hoặc số điện thoại' }]"
                >
                  <a-input v-model:value="loginForm.loginId" placeholder="ID người dùng hoặc số điện thoại">
                    <template #prefix>
                      <user-outlined />
                    </template>
                  </a-input>
                </a-form-item>

                <a-form-item
                  label="Mật khẩu"
                  name="password"
                  :rules="[{ required: true, message: 'Vui lòng nhập mật khẩu' }]"
                >
                  <a-input-password v-model:value="loginForm.password">
                    <template #prefix>
                      <lock-outlined />
                    </template>
                  </a-input-password>
                </a-form-item>

                <a-form-item>
                  <div class="login-options">
                    <a-checkbox v-model:checked="rememberMe" @click="showDevMessage">Ghi nhớ tôi</a-checkbox>
                    <a class="forgot-password" @click="showDevMessage">Quên mật khẩu?</a>
                  </div>
                </a-form-item>

                <a-form-item>
                  <a-button
                    type="primary"
                    html-type="submit"
                    :loading="loading"
                    :disabled="isLocked"
                    block
                  >
                    <span v-if="isLocked">Tài khoản đã bị khóa {{ formatTime(lockRemainingTime) }}</span>
                    <span v-else>Đăng nhập</span>
                  </a-button>
                </a-form-item>

                <!-- Tùy chọn đăng nhập bên thứ ba -->
                <div class="third-party-login">
                  <div class="divider">
                    <span>Phương thức đăng nhập khác</span>
                  </div>
                  <div class="login-icons">
                    <a-tooltip title="Đăng nhập WeChat">
                      <a-button shape="circle" class="login-icon" @click="showDevMessage">
                        <template #icon><wechat-outlined /></template>
                      </a-button>
                    </a-tooltip>
                    <a-tooltip title="Đăng nhập WeChat Work">
                      <a-button shape="circle" class="login-icon" @click="showDevMessage">
                        <template #icon><qrcode-outlined /></template>
                      </a-button>
                    </a-tooltip>
                    <a-tooltip title="Đăng nhập Feishu">
                      <a-button shape="circle" class="login-icon" @click="showDevMessage">
                        <template #icon><thunderbolt-outlined /></template>
                      </a-button>
                    </a-tooltip>
                  </div>
                </div>
              </a-form>
            </div>

            <!-- Nhắc nhở lỗi -->
            <div v-if="errorMessage" class="error-message">
              {{ errorMessage }}
            </div>
          </div>

          <!-- Chân trang -->
          <div class="login-footer">
            <a href="https://github.com/xerrors" target="_blank">Liên hệ chúng tôi</a>
            <a href="https://github.com/xerrors/Yuxi-Know" target="_blank">Trợ giúp sử dụng</a>
            <a href="https://github.com/xerrors/Yuxi-Know/blob/main/LICENSE" target="_blank">Chính sách quyền riêng tư</a>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, computed } from 'vue';
import { useRouter } from 'vue-router';
import { useUserStore } from '@/stores/user';
import { useInfoStore } from '@/stores/info';
import { useAgentStore } from '@/stores/agent';
import { message } from 'ant-design-vue';
import { healthApi } from '@/apis/system_api';
import { UserOutlined, LockOutlined, WechatOutlined, QrcodeOutlined, ThunderboltOutlined, ExclamationCircleOutlined } from '@ant-design/icons-vue';
const router = useRouter();
const userStore = useUserStore();
const infoStore = useInfoStore();
const agentStore = useAgentStore();

// Dữ liệu hiển thị thương hiệu
const loginBgImage = computed(() => {
  return infoStore.organization?.login_bg || '/login-bg.jpg';
});
const brandName = computed(() => {
  const rawName = infoStore.branding?.name ?? '';
  const trimmed = rawName.trim();
  return trimmed || 'Yuxi-Know';
});
const brandSubtitle = computed(() => {
  const rawSubtitle = infoStore.branding?.subtitle ?? '';
  const trimmed = rawSubtitle.trim();
  return trimmed || 'Công cụ quản lý kho kiến thức dựa trên mô hình lớn';
});
const brandDescription = computed(() => {
  const rawDescription = infoStore.branding?.description ?? '';
  const trimmed = rawDescription.trim();
  return trimmed || 'Kết hợp kho kiến thức và sơ đồ tri thức, cung cấp câu trả lời chính xác và toàn diện hơn';
});

// Trạng thái
const isFirstRun = ref(false);
const loading = ref(false);
const errorMessage = ref('');
const rememberMe = ref(false);
const serverStatus = ref('loading');
const serverError = ref('');
const healthChecking = ref(false);

// Trạng thái khóa đăng nhập
const isLocked = ref(false);
const lockRemainingTime = ref(0);
const lockCountdown = ref(null);

// Form đăng nhập
const loginForm = reactive({
  loginId: '', // Hỗ trợ đăng nhập bằng user_id hoặc phone_number
  password: ''
});

// Form khởi tạo quản trị viên
const adminForm = reactive({
  user_id: '', // Đổi thành nhập trực tiếp user_id
  password: '',
  confirmPassword: '',
  phone_number: '' // Trường số điện thoại (tùy chọn)
});

// Nhắc nhở tính năng đang phát triển
const showDevMessage = () => {
  message.info('Tính năng này đang được phát triển, vui lòng chờ đợi!');
};

const goHome = () => {
  router.push('/');
};

// Xóa bộ đếm ngược
const clearLockCountdown = () => {
  if (lockCountdown.value) {
    clearInterval(lockCountdown.value);
    lockCountdown.value = null;
  }
};

// Bắt đầu đếm ngược khóa
const startLockCountdown = (remainingSeconds) => {
  clearLockCountdown();
  isLocked.value = true;
  lockRemainingTime.value = remainingSeconds;

  lockCountdown.value = setInterval(() => {
    lockRemainingTime.value--;
    if (lockRemainingTime.value <= 0) {
      clearLockCountdown();
      isLocked.value = false;
      errorMessage.value = '';
    }
  }, 1000);
};

// Định dạng hiển thị thời gian
const formatTime = (seconds) => {
  if (seconds < 60) {
    return `${seconds} giây`;
  } else if (seconds < 3600) {
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = seconds % 60;
    return `${minutes} phút ${remainingSeconds} giây`;
  } else if (seconds < 86400) {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    return `${hours} giờ ${minutes} phút`;
  } else {
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    return `${days} ngày ${hours} giờ`;
  }
};

// Xác thực xác nhận mật khẩu
const validateConfirmPassword = async (rule, value) => {
  if (value === '') {
    throw new Error('Vui lòng xác nhận mật khẩu');
  }
  if (value !== adminForm.password) {
    throw new Error('Hai lần nhập mật khẩu không khớp');
  }
};

// Xử lý đăng nhập
const handleLogin = async () => {
  // Nếu đang bị khóa, không cho phép đăng nhập
  if (isLocked.value) {
    message.warning(`Tài khoản bị khóa, vui lòng đợi ${formatTime(lockRemainingTime.value)}`);
    return;
  }

  try {
    loading.value = true;
    errorMessage.value = '';
    clearLockCountdown();

    await userStore.login({
      loginId: loginForm.loginId,
      password: loginForm.password
    });

    message.success('Đăng nhập thành công');

    // Lấy đường dẫn chuyển hướng
    const redirectPath = sessionStorage.getItem('redirect') || '/';
    sessionStorage.removeItem('redirect'); // Xóa thông tin chuyển hướng

    // Quyết định mục tiêu chuyển hướng dựa trên vai trò người dùng
    if (redirectPath === '/') {
      // Nếu là quản trị viên, chuyển thẳng đến trang /chat
      if (userStore.isAdmin) {
        router.push('/agent');
        return;
      }

      // Người dùng thường chuyển đến Agent mặc định
      try {
        // Khởi tạo agentStore và lấy thông tin Agent
        await agentStore.initialize();

        // Thử lấy Agent mặc định
        if (agentStore.defaultAgentId) {
          // Nếu tồn tại Agent mặc định, chuyển hướng ngay
          router.push(`/agent/${agentStore.defaultAgentId}`);
          return;
        }

        // Không có Agent mặc định, lấy Agent khả dụng đầu tiên
        const agentIds = Object.keys(agentStore.agents);
        if (agentIds.length > 0) {
          router.push(`/agent/${agentIds[0]}`);
          return;
        }

        // Không có Agent khả dụng, quay về trang chủ
        router.push('/');
      } catch (error) {
        console.error('Lấy thông tin Agent thất bại:', error);
        router.push('/');
      }
    } else {
      // Chuyển hướng đến đường dẫn đã đặt trước khác
      router.push(redirectPath);
    }
  } catch (error) {
    console.error('Đăng nhập thất bại:', error);

    // Kiểm tra xem có phải lỗi khóa không (HTTP 423)
    if (error.status === 423) {
      // Thử lấy thời gian còn lại từ header phản hồi
      let remainingTime = 0;
      if (error.headers && error.headers.get) {
        const lockRemainingHeader = error.headers.get('X-Lock-Remaining');
        if (lockRemainingHeader) {
          remainingTime = parseInt(lockRemainingHeader);
        }
      }

      // Nếu không lấy được từ header, thử phân tích từ thông báo lỗi
      if (remainingTime === 0) {
        const lockTimeMatch = error.message.match(/(\d+)\s*秒/);
        if (lockTimeMatch) {
          remainingTime = parseInt(lockTimeMatch[1]);
        }
      }

      if (remainingTime > 0) {
        startLockCountdown(remainingTime);
        errorMessage.value = `Do đăng nhập thất bại nhiều lần, tài khoản đã bị khóa ${formatTime(remainingTime)}`;
      } else {
        errorMessage.value = error.message || 'Tài khoản bị khóa, vui lòng thử lại sau';
      }
    } else {
      errorMessage.value = error.message || 'Đăng nhập thất bại, vui lòng kiểm tra tên đăng nhập và mật khẩu';
    }
  } finally {
    loading.value = false;
  }
};

// Xử lý khởi tạo quản trị viên
const handleInitialize = async () => {
  try {
    loading.value = true;
    errorMessage.value = '';

    if (adminForm.password !== adminForm.confirmPassword) {
      errorMessage.value = 'Hai lần nhập mật khẩu không khớp';
      return;
    }

    await userStore.initialize({
      user_id: adminForm.user_id,
      password: adminForm.password,
      phone_number: adminForm.phone_number || null // Chuỗi rỗng chuyển thành null
    });

    message.success('Tạo tài khoản quản trị viên thành công');
    router.push('/');
  } catch (error) {
    console.error('Khởi tạo thất bại:', error);
    errorMessage.value = error.message || 'Khởi tạo thất bại, vui lòng thử lại';
  } finally {
    loading.value = false;
  }
};

// Kiểm tra xem có phải chạy lần đầu không
const checkFirstRunStatus = async () => {
  try {
    loading.value = true;
    const isFirst = await userStore.checkFirstRun();
    isFirstRun.value = isFirst;
  } catch (error) {
    console.error('Kiểm tra trạng thái chạy lần đầu thất bại:', error);
    errorMessage.value = 'Hệ thống lỗi, vui lòng thử lại sau';
  } finally {
    loading.value = false;
  }
};

// Kiểm tra trạng thái sức khỏe máy chủ
const checkServerHealth = async () => {
  try {
    healthChecking.value = true;
    const response = await healthApi.checkHealth();
    if (response.status === 'ok') {
      serverStatus.value = 'ok';
    } else {
      serverStatus.value = 'error';
      serverError.value = response.message || 'Trạng thái máy chủ bất thường';
    }
  } catch (error) {
    console.error('Kiểm tra trạng thái sức khỏe máy chủ thất bại:', error);
    serverStatus.value = 'error';
    serverError.value = error.message || 'Không thể kết nối đến máy chủ, vui lòng kiểm tra kết nối mạng';
  } finally {
    healthChecking.value = false;
  }
};

// Khi mount component
onMounted(async () => {
  // Nếu đã đăng nhập, chuyển đến trang chủ
  if (userStore.isLoggedIn) {
    router.push('/');
    return;
  }

  // Đầu tiên kiểm tra trạng thái sức khỏe máy chủ
  await checkServerHealth();

  // Kiểm tra xem có phải chạy lần đầu không
  await checkFirstRunStatus();
});

// Dọn dẹp bộ hẹn giờ khi unmount component
onUnmounted(() => {
  clearLockCountdown();
});
</script>

<style lang="less" scoped>
.login-view {
  height: 100vh;
  width: 100%;
  position: relative;
  padding-top: 0;

  &.has-alert {
    padding-top: 60px;
  }
}

.login-top-action {
  position: absolute;
  top: 24px;
  right: 24px;
  z-index: 10;
}

.back-home-btn {
  color: var(--gray-600);
  font-size: 14px;
  padding: 0 8px;

  &:hover,
  &:focus {
    color: var(--main-color);
    background-color: transparent;
  }
}

.login-layout {
  display: flex;
  min-height: 100%;
  width: 100%;
  background: var(--gray-10);
}

.login-image-section {
  flex: 0 0 52%;
  position: relative;
  overflow: hidden;
  max-height: 100vh;

  .login-bg-image {
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center;
  }

  .image-overlay {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: rgba(0, 0, 0, 0.35);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 72px 64px 36px;
  }

  .brand-info {
    text-align: left;
    color: white;
    max-width: 520px;

    .brand-title {
      font-size: 52px;
      font-weight: 700;
      margin-bottom: 20px;
      text-shadow: 0 3px 6px rgba(0, 0, 0, 0.35);
      letter-spacing: -0.5px;
    }

    .brand-subtitle {
      font-size: 24px;
      font-weight: 500;
      margin-bottom: 24px;
      opacity: 0.92;
      text-shadow: 0 2px 4px rgba(0, 0, 0, 0.28);
      line-height: 1.4;
    }

    .brand-description {
      font-size: 18px;
      line-height: 1.6;
      margin: 0;
      opacity: 0.82;
      text-shadow: 0 1px 3px rgba(0, 0, 0, 0.28);
    }
  }

  .brand-copyright {
    align-self: flex-start;

    p {
      margin: 0;
      font-size: 14px;
      color: rgba(255, 255, 255, 0.7);
      text-shadow: 0 1px 2px rgba(0, 0, 0, 0.5);
      font-weight: 400;
    }
  }
}

.login-form-section {
  flex: 1;
  min-width: 420px;
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 64px 72px;
  background: var(--main-20);
}

.login-container {
  width: 100%;
  max-width: 460px;
  padding: 40px;
  background: var(--gray-0);
  border-radius: 24px;
  border: 1px solid var(--gray-150);
  box-shadow: 0 18px 36px rgba(66, 66, 66, 0.05);
  display: flex;
  flex-direction: column;
  gap: 32px;
}

.login-header {
  display: flex;
  flex-direction: column;
  gap: 8px;
  text-align: left;
}

.login-title {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--gray-600);
  text-transform: uppercase;
}

.login-brand {
  margin: 0;
  font-size: 30px;
  font-weight: 600;
  color: var(--main-color);
  line-height: 1.25;
}

.login-subtitle {
  margin: 0;
  font-size: 16px;
  color: var(--gray-600);
  line-height: 1.6;
}

.login-content {
  display: flex;
  flex-direction: column;
  gap: 24px;

  &.is-initializing {
    gap: 28px;
  }
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  width: 100%;

  :deep(.ant-form) {
    width: 100%;
  }

  :deep(.ant-form-item) {
    margin-bottom: 18px;
  }

  :deep(.ant-input-affix-wrapper) {
    padding: 10px 11px;
    height: auto;
  }

  :deep(.ant-btn) {
    font-size: 16px;
    padding: 0.5rem;
    height: auto;
  }
}

.login-form--init {
  padding: 24px;
  border-radius: 18px;
  background: var(--main-30);
  border: 1px solid var(--main-200);

  h2 {
    margin-bottom: 16px;
    font-size: 22px;
    font-weight: 600;
    color: var(--main-color);
    text-align: left;
  }
}

.login-options {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  gap: 12px;
  flex-wrap: wrap;

  .forgot-password {
    color: var(--main-color);
    font-size: 14px;

    &:hover {
      color: var(--main-bright);
    }
  }
}

.init-tips {
  background: var(--main-20);
  border: 1px solid var(--main-200);
  border-radius: 12px;
  padding: 16px 18px;
  margin-bottom: 20px;
  text-align: left;

  p {
    margin: 4px 0;
    font-size: 13px;
    color: var(--main-700);
    line-height: 1.45;

    &:first-child {
      margin-top: 0;
    }

    &:last-child {
      margin-bottom: 0;
    }
  }
}

.error-message {
  margin-top: 16px;
  padding: 10px 12px;
  background-color: var(--stats-error-bg);
  border: 1px solid rgba(220, 38, 38, 0.25);
  border-radius: 8px;
  color: var(--stats-error-color);
  font-size: 14px;
}

.third-party-login {
  margin-top: 20px;

  .divider {
    position: relative;
    text-align: center;
    margin: 16px 0;

    &::before, &::after {
      content: '';
      position: absolute;
      top: 50%;
      width: calc(50% - 60px);
      height: 1px;
      background-color: var(--gray-200);
    }

    &::before {
      left: 0;
    }

    &::after {
      right: 0;
    }

    span {
      display: inline-block;
      padding: 0 12px;
      background-color: var(--gray-0);
      position: relative;
      color: var(--gray-600);
      font-size: 14px;
    }
  }

  .login-icons {
    display: flex;
    justify-content: center;
    margin-top: 16px;

    .login-icon {
      margin: 0 12px;
      width: 42px;
      height: 42px;
      color: var(--gray-600);
      border: 1px solid var(--gray-300);
      transition: color 0.2s ease, border-color 0.2s ease, background-color 0.2s ease;

      &:hover {
        color: var(--main-color);
        border-color: var(--main-color);
        background-color: var(--main-20);
      }
    }
  }
}


.login-footer {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--gray-150);
  display: flex;
  justify-content: center;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 13px;

  a {
    color: var(--gray-600);
    cursor: pointer;

    &:hover {
      color: var(--main-color);
    }
  }
}

.server-status-alert {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  padding: 12px 20px;
  background: linear-gradient(135deg, #ff4d4f, #ff7875);
  color: white;
  z-index: 1000;
  box-shadow: 0 2px 8px rgba(255, 77, 79, 0.3);

  .alert-content {
    display: flex;
    align-items: center;
    max-width: 1200px;
    margin: 0 auto;

    .alert-icon {
      font-size: 20px;
      margin-right: 12px;
      color: white;
    }

    .alert-text {
      flex: 1;

      .alert-title {
        font-weight: 600;
        font-size: 16px;
        margin-bottom: 2px;
      }

      .alert-message {
        font-size: 14px;
        opacity: 0.9;
      }
    }

    :deep(.ant-btn-link) {
      color: white;
      border-color: white;

      &:hover {
        color: white;
        background-color: rgba(255, 255, 255, 0.1);
      }
    }
  }
}
</style>
