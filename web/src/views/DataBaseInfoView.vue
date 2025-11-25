<template>
<div class="database-info-container">
  <FileDetailModal />

  <FileUploadModal
    v-model:visible="addFilesModalVisible"
  />

  <div class="unified-layout">
    <div class="left-panel" :style="{ width: leftPanelWidth + '%' }">
      <KnowledgeBaseCard />
      <FileTable
        :right-panel-visible="state.rightPanelVisible"
        @show-add-files-modal="showAddFilesModal"
        @toggle-right-panel="toggleRightPanel"
      />
    </div>

    <div class="resize-handle" ref="resizeHandle"></div>

    <div class="right-panel" :style="{ width: (100 - leftPanelWidth) + '%', display: store.state.rightPanelVisible ? 'flex' : 'none' }">
      <a-tabs v-model:activeKey="activeTab" class="knowledge-tabs" :tabBarStyle="{ margin: 0, padding: '0 16px' }">
        <a-tab-pane key="graph" tab="Sơ đồ tri thức" v-if="isGraphSupported">
          <KnowledgeGraphSection
            :visible="true"
            :active="activeTab === 'graph'"
            @toggle-visible="() => {}"
          />
        </a-tab-pane>
        <a-tab-pane key="query" tab="Kiểm tra truy xuất">
          <QuerySection
            ref="querySectionRef"
            :visible="true"
            @toggle-visible="() => {}"
          />
        </a-tab-pane>
        <a-tab-pane key="mindmap" tab="Bản đồ tư duy">
          <MindMapSection
            v-if="databaseId"
            :database-id="databaseId"
            ref="mindmapSectionRef"
          />
        </a-tab-pane>
        <a-tab-pane key="config" tab="Cấu hình truy xuất">
          <SearchConfigTab :database-id="databaseId" />
        </a-tab-pane>
      </a-tabs>
    </div>
  </div>
</div>
</template>

<script setup>
import { onMounted, reactive, ref, watch, onUnmounted, computed } from 'vue';
import { useRoute } from 'vue-router';
import { useDatabaseStore } from '@/stores/database';
import KnowledgeBaseCard from '@/components/KnowledgeBaseCard.vue';
import FileTable from '@/components/FileTable.vue';
import FileDetailModal from '@/components/FileDetailModal.vue';
import FileUploadModal from '@/components/FileUploadModal.vue';
import KnowledgeGraphSection from '@/components/KnowledgeGraphSection.vue';
import QuerySection from '@/components/QuerySection.vue';
import SearchConfigTab from '@/components/SearchConfigTab.vue';
import MindMapSection from '@/components/MindMapSection.vue';

const route = useRoute();
const store = useDatabaseStore();

const databaseId = computed(() => store.databaseId);
const database = computed(() => store.database);
const state = computed(() => store.state);
// Computed property: Có hỗ trợ sơ đồ tri thức không
const isGraphSupported = computed(() => {
  const kbType = database.value.kb_type?.toLowerCase();
  return kbType === 'lightrag';
});

// Logic chuyển Tab - Mặc định thông minh
const activeTab = ref('query');

// Tham chiếu bản đồ tư duy
const mindmapSectionRef = ref(null);

// Tham chiếu khu vực truy vấn
const querySectionRef = ref(null);


const resetGraphStats = () => {
  store.graphStats = {
    total_nodes: 0,
    total_edges: 0,
    displayed_nodes: 0,
    displayed_edges: 0,
    is_truncated: false
  };
};


// LightRAG mặc định hiển thị sơ đồ tri thức
watch(
  () => [databaseId.value, isGraphSupported.value],
  ([newDbId, supported], oldValue = []) => {
    const [oldDbId, previouslySupported] = oldValue;

    if (!newDbId) {
      return;
    }

    if (newDbId && newDbId !== oldDbId) {
      resetGraphStats();
    } else if (!supported && previouslySupported) {
      resetGraphStats();
    }

    if (supported && (newDbId !== oldDbId || previouslySupported === false || previouslySupported === undefined)) {
      activeTab.value = 'graph';
      return;
    }

    if (!supported && activeTab.value === 'graph') {
      activeTab.value = 'query';
    }
  },
  { immediate: true }
);

// Chuyển đổi hiển thị/ẩn bảng bên phải
const toggleRightPanel = () => {
  store.state.rightPanelVisible = !store.state.rightPanelVisible;
};

// Kéo để điều chỉnh kích thước (chỉ theo chiều ngang)
const leftPanelWidth = ref(50);
const isDragging = ref(false);
const resizeHandle = ref(null);

// Popup thêm file
const addFilesModalVisible = ref(false);

// Đánh dấu lần tải đầu tiên
const isInitialLoad = ref(true);

// Hiển thị popup thêm file
const showAddFilesModal = () => {
  addFilesModalVisible.value = true;
};

// Đặt lại trạng thái chọn file
const resetFileSelectionState = () => {
  store.selectedRowKeys = [];
  store.selectedFile = null;
  store.state.fileDetailModalVisible = false;
};

watch(() => route.params.database_id, async (newId, oldId) => {
    // Khi chuyển kho kiến thức, đánh dấu là tải lần đầu
    isInitialLoad.value = true;
    
    store.databaseId = newId;
    resetFileSelectionState();
    resetGraphStats();
    store.stopAutoRefresh();
    await store.getDatabaseInfo(newId, false); // Explicitly load query params on initial load
    store.startAutoRefresh();
  },
  { immediate: true }
);

// Theo dõi thay đổi danh sách file, tự động cập nhật bản đồ tư duy và tạo câu hỏi mẫu
const previousFileCount = ref(0);

watch(
  () => database.value?.files,
  (newFiles, oldFiles) => {
    if (!newFiles) return;
    
    const newFileCount = Object.keys(newFiles).length;
    const oldFileCount = previousFileCount.value;
    
    // Khi tải lần đầu, chỉ cập nhật số lượng, không kích hoạt thao tác nào
    if (isInitialLoad.value) {
      previousFileCount.value = newFileCount;
      isInitialLoad.value = false;
      return;
    }
    
    // Nếu số lượng file thay đổi (tăng hoặc giảm), tạo lại câu hỏi và bản đồ tư duy
    if (newFileCount !== oldFileCount) {
      const changeType = newFileCount > oldFileCount ? 'Tăng' : 'Giảm';
      console.log(`Số lượng file từ ${oldFileCount} ${changeType} đến ${newFileCount}, chuẩn bị tạo lại câu hỏi và bản đồ tư duy`);
      
      // Chỉ cần có file, tạo lại bản đồ tư duy (bất kể tăng hay giảm)
      if (newFileCount > 0) {
        setTimeout(() => {
          if (mindmapSectionRef.value) {
            if (oldFileCount === 0) {
              // Thêm file lần đầu, tạo bản đồ tư duy
              console.log('Thêm file lần đầu, tạo bản đồ tư duy');
              mindmapSectionRef.value.generateMindmap();
            } else {
              // Số lượng file thay đổi (tăng hoặc giảm), tạo lại bản đồ tư duy
              console.log(`Số lượng file thay đổi, tạo lại bản đồ tư duy`);
              mindmapSectionRef.value.refreshMindmap();
            }
          }
        }, 2000); // Chờ 2 giây để backend xử lý xong
      } else {
        // Nếu số lượng file về 0, xóa bản đồ tư duy (nếu cần)
        console.log('Số lượng file là 0, bản đồ tư duy sẽ tự động xóa');
      }
      
      // Chỉ cần có file, tạo lại câu hỏi (bất kể trước đó có câu hỏi hay không)
      if (newFileCount > 0) {
        setTimeout(async () => {
          console.log('Số lượng file thay đổi, kiểm tra xem có cần tạo câu hỏi không, querySectionRef:', querySectionRef.value);
          if (querySectionRef.value) {
            console.log('Bắt đầu tạo lại câu hỏi...');
            await querySectionRef.value.generateSampleQuestions(true);
          } else {
            console.warn('querySectionRef chưa sẵn sàng, thử lại sau');
            // Nếu component chưa sẵn sàng, đợi thêm một chút
            setTimeout(async () => {
              if (querySectionRef.value) {
                console.log('Bắt đầu tạo câu hỏi sau khi trễ...');
                await querySectionRef.value.generateSampleQuestions(true);
              }
            }, 2000);
          }
        }, 3000); // Chờ 3 giây để backend xử lý xong
      } else {
        // Nếu số lượng file về 0, xóa danh sách câu hỏi
        console.log('Số lượng file là 0, xóa danh sách câu hỏi');
        setTimeout(() => {
          if (querySectionRef.value) {
            // Xóa danh sách câu hỏi
            querySectionRef.value.clearQuestions();
          }
        }, 1000);
      }
    }
    
    previousFileCount.value = newFileCount;
  },
  { deep: true }
);

// Khởi động luân chuyển ví dụ khi mount component
onMounted(() => {
  store.databaseId = route.params.database_id;
  resetFileSelectionState();
  store.getDatabaseInfo();
  store.startAutoRefresh();

  // Thêm lắng nghe sự kiện kéo (chỉ theo chiều ngang)
  if (resizeHandle.value) {
    resizeHandle.value.addEventListener('mousedown', handleMouseDown);
  }
});

// Dừng luân chuyển ví dụ khi unmount component
onUnmounted(() => {
  store.stopAutoRefresh();
  if (resizeHandle.value) {
    resizeHandle.value.removeEventListener('mousedown', handleMouseDown);
  }
  document.removeEventListener('mousemove', handleMouseMove);
  document.removeEventListener('mouseup', handleMouseUp);
});

// Chức năng kéo điều chỉnh kích thước
const handleMouseDown = () => {
  isDragging.value = true;
  document.addEventListener('mousemove', handleMouseMove);
  document.addEventListener('mouseup', handleMouseUp);
  document.body.style.cursor = 'col-resize';
  document.body.style.userSelect = 'none';
};

const handleMouseMove = (e) => {
  if (!isDragging.value) return;

  const container = document.querySelector('.unified-layout');
  if (!container) return;

  const containerRect = container.getBoundingClientRect();
  const newWidth = ((e.clientX - containerRect.left) / containerRect.width) * 100;
  leftPanelWidth.value = Math.max(20, Math.min(80, newWidth));
};

const handleMouseUp = () => {
  isDragging.value = false;
  document.removeEventListener('mousemove', handleMouseMove);
  document.removeEventListener('mouseup', handleMouseUp);
  document.body.style.cursor = '';
  document.body.style.userSelect = '';
};

</script>

<style lang="less" scoped>
.db-main-container {
  display: flex;
  width: 100%;
}

.ant-modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.auto-refresh-control {
  display: flex;
  align-items: center;
  gap: 8px;
  border-radius: 6px;

  span {
    color: var(--gray-700);
    font-weight: 500;
    font-size: 14px;
  }

  .ant-switch {
    &.ant-switch-checked {
      background-color: var(--main-color);
    }
  }
}

/* Unified Layout Styles */
.unified-layout {
  display: flex;
  height: 100vh;
  gap: 0;

  .left-panel,
  .right-panel {
    background-color: #fff;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    padding: 8px;
  }

  .left-panel {
    display: flex;
    flex-shrink: 0;
    flex-grow: 1;
    background-color: var(--gray-0);
    padding-right: 0;
    // max-height: calc(100% - 16px);
  }

  .right-panel {
    flex-grow: 1;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    padding-left: 0;
  }

  .resize-handle {
    width: 4px;
    cursor: col-resize;
    background-color: var(--gray-200);
    position: relative;
    z-index: 10;
    flex-shrink: 0;
    height: 30px;
    top: 40%;
    margin: 0 2px;
    border-radius: 4px;
  }
}

/* Style Tab */
.knowledge-tabs {
  height: 100%;
  display: flex;
  flex-direction: column;
  border: 1px solid var(--gray-200);
  border-radius: 12px;

  :deep(.ant-tabs-content) {
    flex: 1;
    height: 100%;
    overflow: hidden;
  }

  :deep(.ant-tabs-tabpane) {
    height: 100%;
    overflow: hidden;
  }

  :deep(.ant-tabs-nav) {
    margin-bottom: 0;
    // background-color: #fff;
    border-bottom: 1px solid var(--gray-200);
  }
}

/* Simplify resize handle */
.resize-handle {
  opacity: 0.8;
}

/* Responsive design for smaller screens */
@media (max-width: 768px) {
  .unified-layout {
    flex-direction: column;
  }

  .unified-layout .left-panel {
    border-right: none;
    border-bottom: 1px solid var(--gray-200);
  }

  .unified-layout .resize-handle {
    width: 100%;
    height: 2px;
    cursor: row-resize;
  }
}

/* Table row selection styling */
:deep(.ant-table-tbody > tr.ant-table-row-selected > td) {
  background-color: var(--main-5);
}

:deep(.ant-table-tbody > tr:hover > td) {
  background-color: var(--main-5);
}
</style>

<style lang="less">
/* Style toàn cục làm phương án dự phòng */
.ant-popover .query-params-compact {
  width: 220px;
}

.ant-popover .query-params-compact .params-loading {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 80px;
}

.ant-popover .query-params-compact .params-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: 10px;
}

.ant-popover .query-params-compact .param-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
}

.ant-popover .query-params-compact .param-item label {
  font-weight: 500;
  color: var(--gray-700);
  margin-right: 8px;
}


/* Improve panel transitions */
.panel-section {
  display: flex;
  flex-direction: column;
  border-radius: 4px;
  transition: all 0.3s;
  min-height: 0;

  &.collapsed {
    height: 36px;
    flex: none;
  }

  .section-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 12px;
    border-bottom: 1px solid #f0f0f0;
    background-color: #fafafa;

    .header-left {
      display: flex;
      align-items: center;
      gap: 12px;
    }

    .section-title {
      font-size: 14px;
      font-weight: 500;
      color: var(--gray-700);
      margin: 0;
    }

    .panel-actions {
      display: flex;
      gap: 0px;
    }
  }

  .content {
    flex: 1;
    min-height: 0;
  }
}

.query-section,
.graph-section {
  .panel-section();

  .content {
    padding: 8px;
    flex: 1;
    overflow: hidden;
  }
}
</style>
