// ============================================================================
// Suzhou Government Service Knowledge Graph — Initialization Script
// Models: Departments, Matters, Materials, Halls, Windows & their relationships
// ============================================================================

// ---- Clear existing data ----
MATCH (n) DETACH DELETE n;

// ============================================================================
// 1. DEPARTMENTS (10 nodes)
// ============================================================================
CREATE (:Department {id: 'DEPT_001', name: '苏州市社保局',           description: '负责全市社会保险管理与服务',                   phone: '0512-12333'});
CREATE (:Department {id: 'DEPT_002', name: '苏州市公安局',           description: '负责全市公安行政管理与户籍治安',                 phone: '0512-110'});
CREATE (:Department {id: 'DEPT_003', name: '苏州住房公积金管理中心', description: '负责全市住房公积金缴存、提取与贷款管理',         phone: '0512-12329'});
CREATE (:Department {id: 'DEPT_004', name: '苏州市不动产登记中心',   description: '负责全市不动产登记、查询与权属管理',             phone: '0512-85808888'});
CREATE (:Department {id: 'DEPT_005', name: '苏州市市场监督管理局',   description: '负责市场主体登记注册与市场监管执法',             phone: '0512-12315'});
CREATE (:Department {id: 'DEPT_006', name: '苏州市税务局',           description: '负责全市税收征收管理与纳税服务',                 phone: '0512-12366'});
CREATE (:Department {id: 'DEPT_007', name: '苏州市卫健委',           description: '负责全市医疗卫生管理与公共卫生服务',             phone: '0512-12320'});
CREATE (:Department {id: 'DEPT_008', name: '苏州市民政局',           description: '负责全市社会救助、婚姻登记与社会组织管理',       phone: '0512-82823000'});
CREATE (:Department {id: 'DEPT_009', name: '苏州市人社局',           description: '负责人力资源管理、就业促进与劳动关系协调',       phone: '0512-12333'});
CREATE (:Department {id: 'DEPT_010', name: '苏州市交通运输局',       description: '负责全市交通运输行业管理与行政许可',             phone: '0512-68820000'});

// ============================================================================
// 2. MATTERS (30 nodes — ~3 per department)
// ============================================================================

// --- 苏州市社保局 DEPT_001 (3 matters) ---
CREATE (:Matter {id: 'M_SB_001', name: '社保参保证明打印',     processing_time: '即时办结', online_supported: true,  department_id: 'DEPT_001'});
CREATE (:Matter {id: 'M_SB_002', name: '社保关系转移接续',     processing_time: '15个工作日', online_supported: false, department_id: 'DEPT_001'});
CREATE (:Matter {id: 'M_SB_003', name: '养老金领取资格认证',   processing_time: '即时办结', online_supported: true,  department_id: 'DEPT_001'});

// --- 苏州市公安局 DEPT_002 (4 matters) ---
CREATE (:Matter {id: 'M_GA_001', name: '居民身份证办理',       processing_time: '20个工作日', online_supported: false, department_id: 'DEPT_002'});
CREATE (:Matter {id: 'M_GA_002', name: '出入境护照办理',       processing_time: '10个工作日', online_supported: true,  department_id: 'DEPT_002'});
CREATE (:Matter {id: 'M_GA_003', name: '户籍迁移登记',         processing_time: '15个工作日', online_supported: false, department_id: 'DEPT_002'});
CREATE (:Matter {id: 'M_GA_004', name: '驾驶证期满换证',       processing_time: '1个工作日',  online_supported: true,  department_id: 'DEPT_002'});

// --- 苏州住房公积金管理中心 DEPT_003 (3 matters) ---
CREATE (:Matter {id: 'M_GJJ_001', name: '住房公积金提取',      processing_time: '3个工作日',  online_supported: true,  department_id: 'DEPT_003'});
CREATE (:Matter {id: 'M_GJJ_002', name: '公积金贷款申请',      processing_time: '15个工作日', online_supported: false, department_id: 'DEPT_003'});
CREATE (:Matter {id: 'M_GJJ_003', name: '公积金账户查询',      processing_time: '即时办结',   online_supported: true,  department_id: 'DEPT_003'});

// --- 苏州市不动产登记中心 DEPT_004 (3 matters) ---
CREATE (:Matter {id: 'M_BDC_001', name: '不动产登记查询',      processing_time: '即时办结',   online_supported: true,  department_id: 'DEPT_004'});
CREATE (:Matter {id: 'M_BDC_002', name: '房屋所有权转移登记',  processing_time: '30个工作日', online_supported: false, department_id: 'DEPT_004'});
CREATE (:Matter {id: 'M_BDC_003', name: '抵押权登记',          processing_time: '10个工作日', online_supported: false, department_id: 'DEPT_004'});

// --- 苏州市市场监督管理局 DEPT_005 (3 matters) ---
CREATE (:Matter {id: 'M_SCJG_001', name: '企业营业执照办理',   processing_time: '5个工作日',  online_supported: true,  department_id: 'DEPT_005'});
CREATE (:Matter {id: 'M_SCJG_002', name: '食品经营许可证办理', processing_time: '20个工作日', online_supported: false, department_id: 'DEPT_005'});
CREATE (:Matter {id: 'M_SCJG_003', name: '企业变更登记',       processing_time: '5个工作日',  online_supported: true,  department_id: 'DEPT_005'});

// --- 苏州市税务局 DEPT_006 (3 matters) ---
CREATE (:Matter {id: 'M_SW_001', name: '个人所得税完税证明',   processing_time: '即时办结',   online_supported: true,  department_id: 'DEPT_006'});
CREATE (:Matter {id: 'M_SW_002', name: '增值税发票申领',       processing_time: '1个工作日',  online_supported: true,  department_id: 'DEPT_006'});
CREATE (:Matter {id: 'M_SW_003', name: '契税缴纳',             processing_time: '即时办结',   online_supported: true,  department_id: 'DEPT_006'});

// --- 苏州市卫健委 DEPT_007 (3 matters) ---
CREATE (:Matter {id: 'M_WJW_001', name: '健康证办理',          processing_time: '5个工作日',  online_supported: false, department_id: 'DEPT_007'});
CREATE (:Matter {id: 'M_WJW_002', name: '出生医学证明办理',    processing_time: '即时办结',   online_supported: false, department_id: 'DEPT_007'});
CREATE (:Matter {id: 'M_WJW_003', name: '医师执业注册',        processing_time: '20个工作日', online_supported: false, department_id: 'DEPT_007'});

// --- 苏州市民政局 DEPT_008 (3 matters) ---
CREATE (:Matter {id: 'M_MZ_001', name: '婚姻登记',             processing_time: '即时办结',   online_supported: false, department_id: 'DEPT_008'});
CREATE (:Matter {id: 'M_MZ_002', name: '低保申请',             processing_time: '30个工作日', online_supported: false, department_id: 'DEPT_008'});
CREATE (:Matter {id: 'M_MZ_003', name: '社会组织登记',         processing_time: '60个工作日', online_supported: false, department_id: 'DEPT_008'});

// --- 苏州市人社局 DEPT_009 (3 matters) ---
CREATE (:Matter {id: 'M_RSJ_001', name: '失业保险金申领',      processing_time: '10个工作日', online_supported: true,  department_id: 'DEPT_009'});
CREATE (:Matter {id: 'M_RSJ_002', name: '就业创业证办理',      processing_time: '5个工作日',  online_supported: true,  department_id: 'DEPT_009'});
CREATE (:Matter {id: 'M_RSJ_003', name: '劳动用工备案',        processing_time: '即时办结',   online_supported: true,  department_id: 'DEPT_009'});

// --- 苏州市交通运输局 DEPT_010 (2 matters) ---
CREATE (:Matter {id: 'M_JTYS_001', name: '道路运输经营许可',    processing_time: '20个工作日', online_supported: false, department_id: 'DEPT_010'});
CREATE (:Matter {id: 'M_JTYS_002', name: '网约车驾驶员资格证',  processing_time: '10个工作日', online_supported: true,  department_id: 'DEPT_010'});

// ============================================================================
// 3. MATERIALS (50 nodes)
// ============================================================================

// --- 身份证件类 ---
CREATE (:Material {id: 'MAT_001', name: '身份证原件',               description: '有效期内的居民身份证原件',                   is_required: true});
CREATE (:Material {id: 'MAT_002', name: '身份证复印件',             description: '身份证正反面复印件',                         is_required: true});
CREATE (:Material {id: 'MAT_003', name: '户口本原件',               description: '申请人户口本原件',                           is_required: true});
CREATE (:Material {id: 'MAT_004', name: '户口本复印件',             description: '户口本首页及本人页复印件',                   is_required: true});
CREATE (:Material {id: 'MAT_005', name: '一寸免冠照片',             description: '近期一寸白底免冠彩色照片',                   is_required: true});
CREATE (:Material {id: 'MAT_006', name: '社保卡',                   description: '苏州市社会保障卡',                           is_required: true});
CREATE (:Material {id: 'MAT_011', name: '居住证',                   description: '苏州市居住证原件',                           is_required: false});
CREATE (:Material {id: 'MAT_012', name: '护照照片',                 description: '符合出入境标准的护照专用照片',               is_required: true});
CREATE (:Material {id: 'MAT_013', name: '结婚证原件',               description: '依法登记的结婚证原件',                       is_required: false});
CREATE (:Material {id: 'MAT_014', name: '结婚证复印件',             description: '结婚证复印件',                               is_required: false});
CREATE (:Material {id: 'MAT_015', name: '驾驶证原件',               description: '有效期内的机动车驾驶证原件',                 is_required: true});
CREATE (:Material {id: 'MAT_016', name: '驾驶证复印件',             description: '驾驶证正副页复印件',                         is_required: true});
CREATE (:Material {id: 'MAT_023', name: '学历证书',                 description: '国家承认的最高学历毕业证书',                 is_required: false});
CREATE (:Material {id: 'MAT_024', name: '学位证书',                 description: '学位授予单位颁发的学位证书',                 is_required: false});
CREATE (:Material {id: 'MAT_033', name: '退伍证',                   description: '军队颁发的退伍证或转业证',                   is_required: false});
CREATE (:Material {id: 'MAT_048', name: '亲属关系证明',             description: '公安或民政部门出具的亲属关系证明',           is_required: false});

// --- 社保公积金类 ---
CREATE (:Material {id: 'MAT_017', name: '公积金联名卡',             description: '住房公积金联名银行卡',                       is_required: true});
CREATE (:Material {id: 'MAT_036', name: '社保缴费记录',             description: '近12个月社会保险缴费明细',                   is_required: false});
CREATE (:Material {id: 'MAT_037', name: '公积金缴存证明',           description: '住房公积金管理中心出具的缴存证明',           is_required: false});

// --- 房产类 ---
CREATE (:Material {id: 'MAT_007', name: '房产证原件',               description: '不动产权证书或房屋所有权证原件',             is_required: false});
CREATE (:Material {id: 'MAT_008', name: '购房合同',                 description: '已在房管部门备案的商品房买卖合同',           is_required: false});
CREATE (:Material {id: 'MAT_019', name: '房屋买卖合同',             description: '存量房买卖合同或商品房买卖合同',             is_required: false});
CREATE (:Material {id: 'MAT_020', name: '契税完税证明',             description: '税务部门出具的契税完税凭证',                 is_required: false});
CREATE (:Material {id: 'MAT_038', name: '不动产登记申请表',         description: '不动产登记中心标准格式申请表',               is_required: true});
CREATE (:Material {id: 'MAT_042', name: '无房证明',                 description: '不动产登记中心出具的个人住房信息查询结果',   is_required: false});

// --- 企业工商类 ---
CREATE (:Material {id: 'MAT_009', name: '营业执照原件',             description: '市场监督管理部门核发的营业执照原件',         is_required: false});
CREATE (:Material {id: 'MAT_010', name: '营业执照复印件',           description: '营业执照复印件（加盖公章）',                 is_required: true});
CREATE (:Material {id: 'MAT_028', name: '食品经营场所证明',         description: '经营场所的房屋产权证明或租赁合同',           is_required: true});
CREATE (:Material {id: 'MAT_029', name: '企业章程',                 description: '依法制定的企业章程',                         is_required: false});
CREATE (:Material {id: 'MAT_044', name: '工商登记信息表',           description: '企业设立/变更登记申请表',                    is_required: true});
CREATE (:Material {id: 'MAT_045', name: '企业名称预先核准通知书',   description: '市场监督管理部门核发的名称预先核准通知书',   is_required: false});
CREATE (:Material {id: 'MAT_050', name: '社会组织章程草案',         description: '拟成立社会组织的章程草案',                   is_required: true});

// --- 税务类 ---
CREATE (:Material {id: 'MAT_035', name: '纳税申报表',               description: '按规定填写的纳税申报表',                     is_required: true});
CREATE (:Material {id: 'MAT_046', name: '车辆购置税完税证明',       description: '税务部门出具的车辆购置税完税凭证',           is_required: false});

// --- 劳动就业类 ---
CREATE (:Material {id: 'MAT_025', name: '劳动合同',                 description: '用人单位与劳动者签订的书面劳动合同',         is_required: false});
CREATE (:Material {id: 'MAT_026', name: '离职证明',                 description: '原单位出具的离职证明或解除劳动关系证明',     is_required: true});
CREATE (:Material {id: 'MAT_043', name: '收入证明',                 description: '单位出具的近6个月工资收入证明',              is_required: true});

// --- 卫健医疗类 ---
CREATE (:Material {id: 'MAT_021', name: '出生医学证明原件',         description: '医院出具的婴儿出生医学证明',                 is_required: true});
CREATE (:Material {id: 'MAT_022', name: '医疗机构执业许可证',       description: '卫生健康部门核发的执业许可证',               is_required: false});
CREATE (:Material {id: 'MAT_0512', name: '健康体检报告',             description: '二级以上医院出具的健康体检报告',             is_required: true});

// --- 交通类 ---
CREATE (:Material {id: 'MAT_030', name: '道路运输车辆登记证',       description: '拟投入运输车辆的登记证书',                   is_required: true});
CREATE (:Material {id: 'MAT_031', name: '网约车平台协议',           description: '与网约车平台签订的服务协议',                 is_required: true});
CREATE (:Material {id: 'MAT_032', name: '机动车行驶证',             description: '公安交管部门核发的机动车行驶证',             is_required: true});

// --- 其他通用类 ---
CREATE (:Material {id: 'MAT_018', name: '银行卡',                   description: '申请人本人的银行借记卡',                     is_required: true});
CREATE (:Material {id: 'MAT_034', name: '低保证明',                 description: '民政部门核发的城乡居民最低生活保障证',       is_required: false});
CREATE (:Material {id: 'MAT_039', name: '授权委托书',               description: '经公证或当面签署的授权委托书',               is_required: false});
CREATE (:Material {id: 'MAT_040', name: '申请人声明',               description: '申请人签署的真实性声明文件',                 is_required: true});
CREATE (:Material {id: 'MAT_041', name: '婚姻状况声明书',           description: '申请人签字确认的婚姻状况声明',               is_required: true});
CREATE (:Material {id: 'MAT_047', name: '居住登记回执',             description: '居住地派出所出具的居住登记回执',             is_required: true});
CREATE (:Material {id: 'MAT_049', name: '户籍迁移证',               description: '迁出地派出所出具的户口迁移证',               is_required: true});

// ============================================================================
// 4. HALLS (5 district service halls)
// ============================================================================
CREATE (:Hall {id: 'HALL_001', name: '苏州市政务服务中心',   address: '苏州市姑苏区三香路998号',     district: '姑苏区', phone: '0512-65770000'});
CREATE (:Hall {id: 'HALL_002', name: '姑苏区政务服务中心',   address: '苏州市姑苏区后湖五路16号',       district: '姑苏区', phone: '0512-82910100'});
CREATE (:Hall {id: 'HALL_003', name: '吴江区政务服务中心',   address: '苏州市吴江区临江大道59号',       district: '吴江区', phone: '0512-88921888'});
CREATE (:Hall {id: 'HALL_004', name: '工业园区政务服务中心',   address: '苏州市工业园区文秀街特1号',        district: '工业园区', phone: '0512-87678698'});
CREATE (:Hall {id: 'HALL_005', name: '相城区政务服务中心',   address: '苏州市相城区墨水江苏路107号',    district: '相城区', phone: '0512-84886666'});

// ============================================================================
// 5. WINDOWS (15 service windows)
// ============================================================================

// --- 苏州市政务服务中心 HALL_001 ---
CREATE (:Window {id: 'WIN_001', name: '综合受理窗口A01',    window_number: 'A01', hall_id: 'HALL_001', service_type: '综合受理'});
CREATE (:Window {id: 'WIN_002', name: '社保专窗B02',       window_number: 'B02', hall_id: 'HALL_001', service_type: '社保服务'});
CREATE (:Window {id: 'WIN_005', name: '公积金专窗D01',     window_number: 'D01', hall_id: 'HALL_001', service_type: '公积金服务'});

// --- 姑苏区政务服务中心 HALL_002 ---
CREATE (:Window {id: 'WIN_003', name: '公安户政专窗C01',   window_number: 'C01', hall_id: 'HALL_002', service_type: '公安户政'});
CREATE (:Window {id: 'WIN_004', name: '出入境专窗C02',     window_number: 'C02', hall_id: 'HALL_002', service_type: '出入境服务'});
CREATE (:Window {id: 'WIN_014', name: '综合受理窗口A03',   window_number: 'A03', hall_id: 'HALL_002', service_type: '综合受理'});

// --- 吴江区政务服务中心 HALL_003 ---
CREATE (:Window {id: 'WIN_006', name: '不动产登记专窗E01', window_number: 'E01', hall_id: 'HALL_003', service_type: '不动产登记'});
CREATE (:Window {id: 'WIN_007', name: '市场监管专窗F01',   window_number: 'F01', hall_id: 'HALL_003', service_type: '市场监管'});
CREATE (:Window {id: 'WIN_012', name: '人社专窗J01',       window_number: 'J01', hall_id: 'HALL_003', service_type: '人社服务'});

// --- 工业园区政务服务中心 HALL_004 ---
CREATE (:Window {id: 'WIN_008', name: '税务专窗G01',       window_number: 'G01', hall_id: 'HALL_004', service_type: '税务服务'});
CREATE (:Window {id: 'WIN_009', name: '综合受理窗口A02',   window_number: 'A02', hall_id: 'HALL_004', service_type: '综合受理'});
CREATE (:Window {id: 'WIN_013', name: '交通运输专窗K01',   window_number: 'K01', hall_id: 'HALL_004', service_type: '交通运输'});

// --- 相城区政务服务中心 HALL_005 ---
CREATE (:Window {id: 'WIN_010', name: '卫健专窗H01',       window_number: 'H01', hall_id: 'HALL_005', service_type: '卫健服务'});
CREATE (:Window {id: 'WIN_011', name: '民政专窗I01',       window_number: 'I01', hall_id: 'HALL_005', service_type: '民政服务'});
CREATE (:Window {id: 'WIN_015', name: '社保专窗B03',       window_number: 'B03', hall_id: 'HALL_005', service_type: '社保服务'});

// ============================================================================
// 6. RELATIONSHIP: BELONGS_TO (Matter -> Department) — 30 edges
// ============================================================================

// DEPT_001 苏州市社保局
MATCH (m:Matter {id: 'M_SB_001'}), (d:Department {id: 'DEPT_001'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_SB_002'}), (d:Department {id: 'DEPT_001'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_SB_003'}), (d:Department {id: 'DEPT_001'}) CREATE (m)-[:BELONGS_TO]->(d);

// DEPT_002 苏州市公安局
MATCH (m:Matter {id: 'M_GA_001'}), (d:Department {id: 'DEPT_002'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_GA_002'}), (d:Department {id: 'DEPT_002'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_GA_003'}), (d:Department {id: 'DEPT_002'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_GA_004'}), (d:Department {id: 'DEPT_002'}) CREATE (m)-[:BELONGS_TO]->(d);

// DEPT_003 苏州住房公积金管理中心
MATCH (m:Matter {id: 'M_GJJ_001'}), (d:Department {id: 'DEPT_003'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_GJJ_002'}), (d:Department {id: 'DEPT_003'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_GJJ_003'}), (d:Department {id: 'DEPT_003'}) CREATE (m)-[:BELONGS_TO]->(d);

// DEPT_004 苏州市不动产登记中心
MATCH (m:Matter {id: 'M_BDC_001'}), (d:Department {id: 'DEPT_004'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_BDC_002'}), (d:Department {id: 'DEPT_004'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_BDC_003'}), (d:Department {id: 'DEPT_004'}) CREATE (m)-[:BELONGS_TO]->(d);

// DEPT_005 苏州市市场监督管理局
MATCH (m:Matter {id: 'M_SCJG_001'}), (d:Department {id: 'DEPT_005'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_SCJG_002'}), (d:Department {id: 'DEPT_005'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_SCJG_003'}), (d:Department {id: 'DEPT_005'}) CREATE (m)-[:BELONGS_TO]->(d);

// DEPT_006 苏州市税务局
MATCH (m:Matter {id: 'M_SW_001'}), (d:Department {id: 'DEPT_006'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_SW_002'}), (d:Department {id: 'DEPT_006'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_SW_003'}), (d:Department {id: 'DEPT_006'}) CREATE (m)-[:BELONGS_TO]->(d);

// DEPT_007 苏州市卫健委
MATCH (m:Matter {id: 'M_WJW_001'}), (d:Department {id: 'DEPT_007'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_WJW_002'}), (d:Department {id: 'DEPT_007'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_WJW_003'}), (d:Department {id: 'DEPT_007'}) CREATE (m)-[:BELONGS_TO]->(d);

// DEPT_008 苏州市民政局
MATCH (m:Matter {id: 'M_MZ_001'}), (d:Department {id: 'DEPT_008'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_MZ_002'}), (d:Department {id: 'DEPT_008'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_MZ_003'}), (d:Department {id: 'DEPT_008'}) CREATE (m)-[:BELONGS_TO]->(d);

// DEPT_009 苏州市人社局
MATCH (m:Matter {id: 'M_RSJ_001'}), (d:Department {id: 'DEPT_009'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_RSJ_002'}), (d:Department {id: 'DEPT_009'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_RSJ_003'}), (d:Department {id: 'DEPT_009'}) CREATE (m)-[:BELONGS_TO]->(d);

// DEPT_010 苏州市交通运输局
MATCH (m:Matter {id: 'M_JTYS_001'}), (d:Department {id: 'DEPT_010'}) CREATE (m)-[:BELONGS_TO]->(d);
MATCH (m:Matter {id: 'M_JTYS_002'}), (d:Department {id: 'DEPT_010'}) CREATE (m)-[:BELONGS_TO]->(d);

// ============================================================================
// 7. RELATIONSHIP: REQUIRES (Matter -> Material) — ~85 edges
// ============================================================================

// --- M_SB_001 社保参保证明打印 (3 materials) ---
MATCH (m:Matter {id: 'M_SB_001'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SB_001'}), (mat:Material {id: 'MAT_006'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SB_001'}), (mat:Material {id: 'MAT_036'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_SB_002 社保关系转移接续 (3 materials) ---
MATCH (m:Matter {id: 'M_SB_002'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SB_002'}), (mat:Material {id: 'MAT_006'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SB_002'}), (mat:Material {id: 'MAT_026'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_SB_003 养老金领取资格认证 (3 materials) ---
MATCH (m:Matter {id: 'M_SB_003'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SB_003'}), (mat:Material {id: 'MAT_005'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SB_003'}), (mat:Material {id: 'MAT_006'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_GA_001 居民身份证办理 (4 materials) ---
MATCH (m:Matter {id: 'M_GA_001'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GA_001'}), (mat:Material {id: 'MAT_003'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GA_001'}), (mat:Material {id: 'MAT_005'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GA_001'}), (mat:Material {id: 'MAT_047'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_GA_002 出入境护照办理 (3 materials) ---
MATCH (m:Matter {id: 'M_GA_002'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GA_002'}), (mat:Material {id: 'MAT_003'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GA_002'}), (mat:Material {id: 'MAT_012'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_GA_003 户籍迁移登记 (3 materials) ---
MATCH (m:Matter {id: 'M_GA_003'}), (mat:Material {id: 'MAT_003'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GA_003'}), (mat:Material {id: 'MAT_004'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GA_003'}), (mat:Material {id: 'MAT_049'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_GA_004 驾驶证期满换证 (3 materials) ---
MATCH (m:Matter {id: 'M_GA_004'}), (mat:Material {id: 'MAT_015'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GA_004'}), (mat:Material {id: 'MAT_016'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GA_004'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_GJJ_001 住房公积金提取 (3 materials) ---
MATCH (m:Matter {id: 'M_GJJ_001'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GJJ_001'}), (mat:Material {id: 'MAT_017'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GJJ_001'}), (mat:Material {id: 'MAT_007'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_GJJ_002 公积金贷款申请 (3 materials) ---
MATCH (m:Matter {id: 'M_GJJ_002'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GJJ_002'}), (mat:Material {id: 'MAT_007'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GJJ_002'}), (mat:Material {id: 'MAT_037'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_GJJ_003 公积金账户查询 (2 materials) ---
MATCH (m:Matter {id: 'M_GJJ_003'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_GJJ_003'}), (mat:Material {id: 'MAT_017'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_BDC_001 不动产登记查询 (2 materials) ---
MATCH (m:Matter {id: 'M_BDC_001'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_BDC_001'}), (mat:Material {id: 'MAT_038'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_BDC_002 房屋所有权转移登记 (4 materials) ---
MATCH (m:Matter {id: 'M_BDC_002'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_BDC_002'}), (mat:Material {id: 'MAT_007'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_BDC_002'}), (mat:Material {id: 'MAT_019'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_BDC_002'}), (mat:Material {id: 'MAT_020'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_BDC_003 抵押权登记 (3 materials) ---
MATCH (m:Matter {id: 'M_BDC_003'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_BDC_003'}), (mat:Material {id: 'MAT_007'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_BDC_003'}), (mat:Material {id: 'MAT_039'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_SCJG_001 企业营业执照办理 (4 materials) ---
MATCH (m:Matter {id: 'M_SCJG_001'}), (mat:Material {id: 'MAT_009'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SCJG_001'}), (mat:Material {id: 'MAT_029'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SCJG_001'}), (mat:Material {id: 'MAT_044'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SCJG_001'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_SCJG_002 食品经营许可证办理 (4 materials) ---
MATCH (m:Matter {id: 'M_SCJG_002'}), (mat:Material {id: 'MAT_009'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SCJG_002'}), (mat:Material {id: 'MAT_010'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SCJG_002'}), (mat:Material {id: 'MAT_028'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SCJG_002'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_SCJG_003 企业变更登记 (4 materials) ---
MATCH (m:Matter {id: 'M_SCJG_003'}), (mat:Material {id: 'MAT_009'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SCJG_003'}), (mat:Material {id: 'MAT_010'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SCJG_003'}), (mat:Material {id: 'MAT_044'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SCJG_003'}), (mat:Material {id: 'MAT_029'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_SW_001 个人所得税完税证明 (2 materials) ---
MATCH (m:Matter {id: 'M_SW_001'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SW_001'}), (mat:Material {id: 'MAT_035'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_SW_002 增值税发票申领 (4 materials) ---
MATCH (m:Matter {id: 'M_SW_002'}), (mat:Material {id: 'MAT_009'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SW_002'}), (mat:Material {id: 'MAT_010'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SW_002'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SW_002'}), (mat:Material {id: 'MAT_035'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_SW_003 契税缴纳 (3 materials) ---
MATCH (m:Matter {id: 'M_SW_003'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SW_003'}), (mat:Material {id: 'MAT_007'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_SW_003'}), (mat:Material {id: 'MAT_020'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_WJW_001 健康证办理 (3 materials) ---
MATCH (m:Matter {id: 'M_WJW_001'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_WJW_001'}), (mat:Material {id: 'MAT_005'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_WJW_001'}), (mat:Material {id: 'MAT_0512'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_WJW_002 出生医学证明办理 (3 materials) ---
MATCH (m:Matter {id: 'M_WJW_002'}), (mat:Material {id: 'MAT_021'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_WJW_002'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_WJW_002'}), (mat:Material {id: 'MAT_013'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_WJW_003 医师执业注册 (4 materials) ---
MATCH (m:Matter {id: 'M_WJW_003'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_WJW_003'}), (mat:Material {id: 'MAT_023'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_WJW_003'}), (mat:Material {id: 'MAT_024'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_WJW_003'}), (mat:Material {id: 'MAT_022'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_MZ_001 婚姻登记 (4 materials) ---
MATCH (m:Matter {id: 'M_MZ_001'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_MZ_001'}), (mat:Material {id: 'MAT_003'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_MZ_001'}), (mat:Material {id: 'MAT_005'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_MZ_001'}), (mat:Material {id: 'MAT_041'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_MZ_002 低保申请 (4 materials) ---
MATCH (m:Matter {id: 'M_MZ_002'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_MZ_002'}), (mat:Material {id: 'MAT_003'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_MZ_002'}), (mat:Material {id: 'MAT_004'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_MZ_002'}), (mat:Material {id: 'MAT_034'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_MZ_003 社会组织登记 (3 materials) ---
MATCH (m:Matter {id: 'M_MZ_003'}), (mat:Material {id: 'MAT_009'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_MZ_003'}), (mat:Material {id: 'MAT_029'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_MZ_003'}), (mat:Material {id: 'MAT_050'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_RSJ_001 失业保险金申领 (4 materials) ---
MATCH (m:Matter {id: 'M_RSJ_001'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_RSJ_001'}), (mat:Material {id: 'MAT_006'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_RSJ_001'}), (mat:Material {id: 'MAT_026'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_RSJ_001'}), (mat:Material {id: 'MAT_025'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_RSJ_002 就业创业证办理 (3 materials) ---
MATCH (m:Matter {id: 'M_RSJ_002'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_RSJ_002'}), (mat:Material {id: 'MAT_005'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_RSJ_002'}), (mat:Material {id: 'MAT_023'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_RSJ_003 劳动用工备案 (4 materials) ---
MATCH (m:Matter {id: 'M_RSJ_003'}), (mat:Material {id: 'MAT_009'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_RSJ_003'}), (mat:Material {id: 'MAT_025'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_RSJ_003'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_RSJ_003'}), (mat:Material {id: 'MAT_010'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_JTYS_001 道路运输经营许可 (4 materials) ---
MATCH (m:Matter {id: 'M_JTYS_001'}), (mat:Material {id: 'MAT_009'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_JTYS_001'}), (mat:Material {id: 'MAT_030'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_JTYS_001'}), (mat:Material {id: 'MAT_032'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_JTYS_001'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);

// --- M_JTYS_002 网约车驾驶员资格证 (4 materials) ---
MATCH (m:Matter {id: 'M_JTYS_002'}), (mat:Material {id: 'MAT_001'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_JTYS_002'}), (mat:Material {id: 'MAT_015'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_JTYS_002'}), (mat:Material {id: 'MAT_031'}) CREATE (m)-[:REQUIRES]->(mat);
MATCH (m:Matter {id: 'M_JTYS_002'}), (mat:Material {id: 'MAT_047'}) CREATE (m)-[:REQUIRES]->(mat);

// ============================================================================
// 8. RELATIONSHIP: HANDLED_AT (Matter -> Window) — 45 edges
// ============================================================================

// --- 社保局 matters ---
MATCH (m:Matter {id: 'M_SB_001'}), (w:Window {id: 'WIN_002'}) CREATE (m)-[:HANDLED_AT]->(w);  // 社保专窗B02
MATCH (m:Matter {id: 'M_SB_001'}), (w:Window {id: 'WIN_015'}) CREATE (m)-[:HANDLED_AT]->(w);  // 社保专窗B03
MATCH (m:Matter {id: 'M_SB_002'}), (w:Window {id: 'WIN_002'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_SB_002'}), (w:Window {id: 'WIN_015'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_SB_003'}), (w:Window {id: 'WIN_002'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_SB_003'}), (w:Window {id: 'WIN_015'}) CREATE (m)-[:HANDLED_AT]->(w);

// --- 公安局 matters ---
MATCH (m:Matter {id: 'M_GA_001'}), (w:Window {id: 'WIN_003'}) CREATE (m)-[:HANDLED_AT]->(w);  // 公安户政专窗C01
MATCH (m:Matter {id: 'M_GA_001'}), (w:Window {id: 'WIN_014'}) CREATE (m)-[:HANDLED_AT]->(w);  // 综合A03
MATCH (m:Matter {id: 'M_GA_002'}), (w:Window {id: 'WIN_004'}) CREATE (m)-[:HANDLED_AT]->(w);  // 出入境专窗C02
MATCH (m:Matter {id: 'M_GA_003'}), (w:Window {id: 'WIN_003'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_GA_003'}), (w:Window {id: 'WIN_014'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_GA_004'}), (w:Window {id: 'WIN_003'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_GA_004'}), (w:Window {id: 'WIN_001'}) CREATE (m)-[:HANDLED_AT]->(w);  // 综合A01

// --- 公积金中心 matters ---
MATCH (m:Matter {id: 'M_GJJ_001'}), (w:Window {id: 'WIN_005'}) CREATE (m)-[:HANDLED_AT]->(w);  // 公积金专窗D01
MATCH (m:Matter {id: 'M_GJJ_002'}), (w:Window {id: 'WIN_005'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_GJJ_003'}), (w:Window {id: 'WIN_005'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_GJJ_003'}), (w:Window {id: 'WIN_001'}) CREATE (m)-[:HANDLED_AT]->(w);

// --- 不动产登记中心 matters ---
MATCH (m:Matter {id: 'M_BDC_001'}), (w:Window {id: 'WIN_006'}) CREATE (m)-[:HANDLED_AT]->(w);  // 不动产登记专窗E01
MATCH (m:Matter {id: 'M_BDC_001'}), (w:Window {id: 'WIN_001'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_BDC_002'}), (w:Window {id: 'WIN_006'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_BDC_003'}), (w:Window {id: 'WIN_006'}) CREATE (m)-[:HANDLED_AT]->(w);

// --- 市场监管局 matters ---
MATCH (m:Matter {id: 'M_SCJG_001'}), (w:Window {id: 'WIN_007'}) CREATE (m)-[:HANDLED_AT]->(w);  // 市场监管专窗F01
MATCH (m:Matter {id: 'M_SCJG_001'}), (w:Window {id: 'WIN_001'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_SCJG_001'}), (w:Window {id: 'WIN_009'}) CREATE (m)-[:HANDLED_AT]->(w);  // 综合A02
MATCH (m:Matter {id: 'M_SCJG_002'}), (w:Window {id: 'WIN_007'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_SCJG_003'}), (w:Window {id: 'WIN_007'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_SCJG_003'}), (w:Window {id: 'WIN_001'}) CREATE (m)-[:HANDLED_AT]->(w);

// --- 税务局 matters ---
MATCH (m:Matter {id: 'M_SW_001'}), (w:Window {id: 'WIN_008'}) CREATE (m)-[:HANDLED_AT]->(w);  // 税务专窗G01
MATCH (m:Matter {id: 'M_SW_001'}), (w:Window {id: 'WIN_009'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_SW_002'}), (w:Window {id: 'WIN_008'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_SW_003'}), (w:Window {id: 'WIN_008'}) CREATE (m)-[:HANDLED_AT]->(w);

// --- 卫健委 matters ---
MATCH (m:Matter {id: 'M_WJW_001'}), (w:Window {id: 'WIN_010'}) CREATE (m)-[:HANDLED_AT]->(w);  // 卫健专窗H01
MATCH (m:Matter {id: 'M_WJW_002'}), (w:Window {id: 'WIN_010'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_WJW_003'}), (w:Window {id: 'WIN_010'}) CREATE (m)-[:HANDLED_AT]->(w);

// --- 民政局 matters ---
MATCH (m:Matter {id: 'M_MZ_001'}), (w:Window {id: 'WIN_011'}) CREATE (m)-[:HANDLED_AT]->(w);  // 民政专窗I01
MATCH (m:Matter {id: 'M_MZ_002'}), (w:Window {id: 'WIN_011'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_MZ_003'}), (w:Window {id: 'WIN_011'}) CREATE (m)-[:HANDLED_AT]->(w);

// --- 人社局 matters ---
MATCH (m:Matter {id: 'M_RSJ_001'}), (w:Window {id: 'WIN_012'}) CREATE (m)-[:HANDLED_AT]->(w);  // 人社专窗J01
MATCH (m:Matter {id: 'M_RSJ_002'}), (w:Window {id: 'WIN_012'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_RSJ_002'}), (w:Window {id: 'WIN_009'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_RSJ_003'}), (w:Window {id: 'WIN_012'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_RSJ_003'}), (w:Window {id: 'WIN_009'}) CREATE (m)-[:HANDLED_AT]->(w);

// --- 交通运输局 matters ---
MATCH (m:Matter {id: 'M_JTYS_001'}), (w:Window {id: 'WIN_013'}) CREATE (m)-[:HANDLED_AT]->(w);  // 交通运输专窗K01
MATCH (m:Matter {id: 'M_JTYS_002'}), (w:Window {id: 'WIN_013'}) CREATE (m)-[:HANDLED_AT]->(w);
MATCH (m:Matter {id: 'M_JTYS_002'}), (w:Window {id: 'WIN_009'}) CREATE (m)-[:HANDLED_AT]->(w);

// ============================================================================
// 9. RELATIONSHIP: LOCATED_IN (Window -> Hall) — 15 edges
// ============================================================================
MATCH (w:Window {id: 'WIN_001'}), (h:Hall {id: 'HALL_001'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_002'}), (h:Hall {id: 'HALL_001'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_005'}), (h:Hall {id: 'HALL_001'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_003'}), (h:Hall {id: 'HALL_002'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_004'}), (h:Hall {id: 'HALL_002'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_014'}), (h:Hall {id: 'HALL_002'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_006'}), (h:Hall {id: 'HALL_003'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_007'}), (h:Hall {id: 'HALL_003'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_012'}), (h:Hall {id: 'HALL_003'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_008'}), (h:Hall {id: 'HALL_004'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_009'}), (h:Hall {id: 'HALL_004'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_013'}), (h:Hall {id: 'HALL_004'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_010'}), (h:Hall {id: 'HALL_005'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_011'}), (h:Hall {id: 'HALL_005'}) CREATE (w)-[:LOCATED_IN]->(h);
MATCH (w:Window {id: 'WIN_015'}), (h:Hall {id: 'HALL_005'}) CREATE (w)-[:LOCATED_IN]->(h);

// ============================================================================
// 10. RELATIONSHIP: PREREQUISITE (Matter -> Matter) — 5 edges
// ============================================================================

// 出入境护照办理 requires a valid 居民身份证 first
MATCH (m1:Matter {id: 'M_GA_002'}), (m2:Matter {id: 'M_GA_001'}) CREATE (m1)-[:PREREQUISITE]->(m2);

// 企业变更登记 requires 企业营业执照办理 first
MATCH (m1:Matter {id: 'M_SCJG_003'}), (m2:Matter {id: 'M_SCJG_001'}) CREATE (m1)-[:PREREQUISITE]->(m2);

// 房屋所有权转移登记 requires 不动产登记查询 to verify current ownership
MATCH (m1:Matter {id: 'M_BDC_002'}), (m2:Matter {id: 'M_BDC_001'}) CREATE (m1)-[:PREREQUISITE]->(m2);

// 抵押权登记 requires 不动产登记查询 to verify current ownership
MATCH (m1:Matter {id: 'M_BDC_003'}), (m2:Matter {id: 'M_BDC_001'}) CREATE (m1)-[:PREREQUISITE]->(m2);

// 增值税发票申领 requires 企业营业执照办理 first (need a business license for tax invoices)
MATCH (m1:Matter {id: 'M_SW_002'}), (m2:Matter {id: 'M_SCJG_001'}) CREATE (m1)-[:PREREQUISITE]->(m2);

// ============================================================================
// Done.
// ============================================================================
