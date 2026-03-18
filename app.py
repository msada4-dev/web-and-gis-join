# استيراد المكتبات المطلوبة

# مكتبة Streamlit لبناء واجهة التطبيق
import streamlit as st

# مكتبة os للتعامل مع الملفات والمسارات
import os

# مكتبة zipfile لفك ضغط ملفات Shapefile المضغوطة
import zipfile

# مكتبة tempfile لإنشاء مجلد مؤقت لحفظ الملفات المرفوعة
import tempfile

# مكتبة pandas لاستخدامها في بعض عمليات الدمج الجدولي
import pandas as pd

# مكتبة GeoPandas لقراءة ومعالجة البيانات الجغرافية
import geopandas as gpd

# مكتبة Folium لإنشاء الخرائط التفاعلية
import folium

# أداة لعرض خرائط Folium داخل Streamlit
from streamlit_folium import st_folium


# إعداد الصفحة
# تحديد اسم الصفحة وطريقة عرضها
st.set_page_config(page_title="Web GIS Join App", layout="wide")


# تنسيق الواجهة
# هنا نضيف بعض اللمسات البسيطة لتحسين شكل التطبيق
# تم اختيار ألوان واضحة بحيث يكون النص داكنًا والخلفية فاتحة
st.markdown("""
<style>
.main-title {
    background: linear-gradient(90deg, #dbeafe, #e0f2fe);
    color: #0f172a;
    padding: 16px;
    border-radius: 12px;
    font-size: 30px;
    font-weight: bold;
    margin-bottom: 12px;
    border: 1px solid #bfdbfe;
}
.info-box {
    background-color: #f8fafc;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 12px;
    padding: 14px;
    margin-bottom: 14px;
}
.section-title {
    color: #1d4ed8;
    font-size: 22px;
    font-weight: bold;
    margin-top: 10px;
    margin-bottom: 10px;
}
</style>
""", unsafe_allow_html=True)


# استخدام session_state لحفظ النتائج
# هذا الجزء مهم حتى لا تختفي النتيجة عند تحديث الصفحة
if "result_gdf" not in st.session_state:
    st.session_state.result_gdf = None

if "result_type" not in st.session_state:
    st.session_state.result_type = ""


# دالة قراءة الملفات الجغرافية
# هذه الدالة تستقبل ملفًا مرفوعا وتقرأه سواء كان:
# 1) Shapefile ZIP
# 2) GeoJSON / JSON
# ثم تُرجع الطبقة الجغرافية GeoDataFrame
def read_layer(uploaded_file):
    try:
        # إنشاء مجلد مؤقت
        temp_dir = tempfile.mkdtemp()

        # اسم الملف بصيغة صغيرة لتسهيل التحقق من الامتداد
        file_name = uploaded_file.name.lower()

        # تحديد مسار حفظ الملف داخل المجلد المؤقت
        file_path = os.path.join(temp_dir, uploaded_file.name)

        # حفظ الملف المرفوع على القرص
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())

        # إذا كان الملف ZIP فهذا يعني أنه Shapefile مضغوط
        if file_name.endswith(".zip"):
            # إنشاء مجلد فرعي لفك الضغط
            extract_dir = os.path.join(temp_dir, "unzipped")
            os.makedirs(extract_dir, exist_ok=True)

            # فك ضغط الملف
            with zipfile.ZipFile(file_path, "r") as zip_ref:
                zip_ref.extractall(extract_dir)

            # البحث عن ملف shp داخل المجلد
            shp_path = None
            for root, dirs, files in os.walk(extract_dir):
                for file in files:
                    if file.lower().endswith(".shp"):
                        shp_path = os.path.join(root, file)
                        break

            # إذا لم يتم العثور على shp
            if shp_path is None:
                raise ValueError("No .shp file found inside the ZIP archive.")

            # قراءة الطبقة
            gdf = gpd.read_file(shp_path)

        # إذا كان GeoJSON أو JSON نقرأه مباشرة
        elif file_name.endswith(".geojson") or file_name.endswith(".json"):
            gdf = gpd.read_file(file_path)

        # غير ذلك يعتبر امتدادا غير مدعوم
        else:
            raise ValueError("Unsupported file format. Please upload ZIP or GeoJSON.")

        # التحقق من أن الطبقة ليست فارغة
        if gdf.empty:
            raise ValueError("The uploaded layer is empty.")

        # التحقق من وجود عمود geometry
        if "geometry" not in gdf.columns:
            raise ValueError("The uploaded layer does not contain geometry.")

        return gdf, None

    except Exception as e:
        return None, str(e)


# دالة تجهيز نظام الإحداثيات CRS
# إذا كانت الطبقة لا تحتوي على CRS نضع EPSG:4326 كنظام افتراضي
# هذا يفيد في عرض الخرائط ومنع بعض الأخطاء
def prepare_crs(gdf):
    if gdf is not None and gdf.crs is None:
        gdf = gdf.set_crs(epsg=4326)
    return gdf


# دالة عرض الخريطة
# هذه الدالة:
# 1) تستقبل طبقة جغرافية
# 2) تجهز نظام الإحداثيات
# 3) تحولها إلى EPSG:4326 المناسب للخرائط
# 4) تعرضها داخل التطبيق باستخدام Folium
def display_map(gdf, key):
    try:
        # تجهيز نظام الإحداثيات
        gdf = prepare_crs(gdf)

        # تحويل الطبقة إلى النظام الجغرافي العالمي المناسب للخرائط
        gdf_4326 = gdf.to_crs(epsg=4326).copy()

        # تحويل الأعمدة الوصفية إلى نص لتفادي مشاكل JSON
        for col in gdf_4326.columns:
            if col != "geometry":
                gdf_4326[col] = gdf_4326[col].astype(str)

        # استخراج الحدود
        minx, miny, maxx, maxy = gdf_4326.total_bounds

        # إنشاء خريطة
        m = folium.Map()

        # إضافة الطبقة إلى الخريطة
        folium.GeoJson(gdf_4326.__geo_interface__).add_to(m)

        # جعل الخريطة تقترب تلقائيًا من حدود الطبقة
        m.fit_bounds([[miny, minx], [maxy, maxx]])

        # عرض الخريطة داخل Streamlit
        st_folium(m, width=650, height=380, key=key)

    except Exception as e:
        st.error(f"Map display error: {e}")


# دالة الربط المكاني Spatial Join
# تقوم هذه الدالة بربط الطبقتين اعتمادا على العلاقة المكانية
# مثل intersects أو within أو contains
def spatial_join(left_gdf, right_gdf, predicate):
    try:
        # تجهيز CRS للطبقتين
        left_gdf = prepare_crs(left_gdf)
        right_gdf = prepare_crs(right_gdf)

        # توحيد نظام الإحداثيات إذا كان مختلفًا
        if left_gdf.crs != right_gdf.crs:
            right_gdf = right_gdf.to_crs(left_gdf.crs)

        # تنفيذ الربط المكاني
        result = gpd.sjoin(
            left_gdf,
            right_gdf,
            how="inner",
            predicate=predicate
        )

        return result

    except Exception as e:
        st.error(f"Spatial Join Error: {e}")
        return None


# دالة الربط الوصفي Attribute Join
# تقوم هذه الدالة بدمج جدول الطبقة الأولى مع جدول الطبقة الثانية
# اعتمادًا على الأعمدة التي يختارها المستخدم
def attribute_join(left_gdf, right_gdf, left_field, right_field, join_type):
    try:
        # تجهيز CRS
        left_gdf = prepare_crs(left_gdf)
        right_gdf = prepare_crs(right_gdf)

        # حذف geometry من الطبقة الثانية لتجنب تعارض الهندسة
        right_no_geometry = right_gdf.drop(columns="geometry", errors="ignore")

        # تنفيذ الدمج الجدولي
        merged_df = left_gdf.merge(
            right_no_geometry,
            left_on=left_field,
            right_on=right_field,
            how=join_type,
            suffixes=("_left", "_right")
        )

        # تحويل الناتج إلى GeoDataFrame مع الحفاظ على Geometry من الطبقة الأولى
        result = gpd.GeoDataFrame(
            merged_df,
            geometry="geometry",
            crs=left_gdf.crs
        )

        return result

    except Exception as e:
        st.error(f"Attribute Join Error: {e}")
        return None


# واجهة التطبيق الرئيسية

# عنوان التطبيق
st.markdown('<div class="main-title">Web GIS Join Application</div>', unsafe_allow_html=True)

# وصف التطبيق
st.markdown("""
<div class="info-box">
This application allows the user to:
<ul>
<li>Upload two geographic layers</li>
<li>Read Shapefile ZIP or GeoJSON files</li>
<li>Perform Spatial Join or Attribute Join</li>
<li>View the results in tables and interactive maps</li>
<li>Download the output as GeoJSON</li>
</ul>
</div>
""", unsafe_allow_html=True)

# رسالة تعليمات للمستخدم
st.info("Upload both layers first, then choose the required operation from the sidebar.")


# الشريط الجانبي Sidebar

# عنوان قسم التحكم
st.sidebar.header("Control Panel")

# اختيار نوع العملية
operation_type = st.sidebar.selectbox(
    "Select Join Type",
    ["Spatial Join", "Attribute Join"]
)

# متغيرات ستستخدم لاحقًا
spatial_predicate = None
attribute_left_field = None
attribute_right_field = None
attribute_join_type = None

# إذا اختار المستخدم الربط المكاني تظهر له العلاقات المكانية
if operation_type == "Spatial Join":
    spatial_predicate = st.sidebar.selectbox(
        "Select Spatial Relationship",
        ["intersects", "contains", "within"]
    )


# قسم رفع الملفات
st.markdown('<div class="section-title">Upload Files</div>', unsafe_allow_html=True)

# رفع الملف الأول
left_file = st.file_uploader(
    "Upload Left Layer (ZIP or GeoJSON)",
    type=["zip", "geojson", "json"]
)

# رفع الملف الثاني
right_file = st.file_uploader(
    "Upload Right Layer (ZIP or GeoJSON)",
    type=["zip", "geojson", "json"]
)


# قراءة الملفات
left_gdf = None
right_gdf = None

# قراءة الملف الأول
if left_file is not None:
    left_gdf, left_error = read_layer(left_file)

    if left_error:
        st.error(f"Left layer error: {left_error}")
    else:
        left_gdf = prepare_crs(left_gdf)
        st.success("Left layer loaded successfully")

# قراءة الملف الثاني
if right_file is not None:
    right_gdf, right_error = read_layer(right_file)

    if right_error:
        st.error(f"Right layer error: {right_error}")
    else:
        right_gdf = prepare_crs(right_gdf)
        st.success("Right layer loaded successfully")



# عرض أول 5 صفوف

# عرض معاينة الملف الأول
if left_gdf is not None:
    st.markdown('<div class="section-title">Left Layer Preview</div>', unsafe_allow_html=True)
    st.dataframe(left_gdf.head())

# عرض معاينة الملف الثاني
if right_gdf is not None:
    st.markdown('<div class="section-title">Right Layer Preview</div>', unsafe_allow_html=True)
    st.dataframe(right_gdf.head())


# عرض الخرائط
col1, col2 = st.columns(2)

# خريطة الطبقة الأولى
if left_gdf is not None:
    with col1:
        st.markdown('<div class="section-title">Left Layer Map</div>', unsafe_allow_html=True)
        display_map(left_gdf, "left_map")

# خريطة الطبقة الثانية
if right_gdf is not None:
    with col2:
        st.markdown('<div class="section-title">Right Layer Map</div>', unsafe_allow_html=True)
        display_map(right_gdf, "right_map")


# إعدادات الربط الوصفي
# إذا اختار المستخدم Attribute Join تظهر له حقول الاختيار
if operation_type == "Attribute Join" and left_gdf is not None and right_gdf is not None:
    st.markdown('<div class="section-title">Attribute Join Settings</div>', unsafe_allow_html=True)

    attribute_left_field = st.selectbox(
        "Select field from Left Layer",
        left_gdf.columns.tolist()
    )

    attribute_right_field = st.selectbox(
        "Select field from Right Layer",
        right_gdf.columns.tolist()
    )

    attribute_join_type = st.selectbox(
        "Select join type",
        ["left", "right", "inner", "outer"]
    )


# تنفيذ العمليات

# تنفيذ الربط المكاني
if operation_type == "Spatial Join":
    st.markdown('<div class="section-title">Spatial Join</div>', unsafe_allow_html=True)

    if st.button("Run Spatial Join"):
        if left_gdf is None or right_gdf is None:
            st.error("Please upload both files first.")
        else:
            result = spatial_join(left_gdf, right_gdf, spatial_predicate)

            if result is not None:
                st.session_state.result_gdf = result
                st.session_state.result_type = "Spatial Join"
                st.success("Spatial Join completed successfully")

# تنفيذ الربط الوصفي
elif operation_type == "Attribute Join":
    st.markdown('<div class="section-title">Attribute Join</div>', unsafe_allow_html=True)

    if st.button("Run Attribute Join"):
        if left_gdf is None or right_gdf is None:
            st.error("Please upload both files first.")
        else:
            result = attribute_join(
                left_gdf,
                right_gdf,
                attribute_left_field,
                attribute_right_field,
                attribute_join_type
            )

            if result is not None:
                st.session_state.result_gdf = result
                st.session_state.result_type = "Attribute Join"
                st.success("Attribute Join completed successfully")


# عرض النتائج
if st.session_state.result_gdf is not None:
    result_gdf = st.session_state.result_gdf

    st.markdown('<div class="section-title">Join Results</div>', unsafe_allow_html=True)

    # عرض نوع العملية
    st.write(f"Operation Type: {st.session_state.result_type}")

    # عرض عدد الصفوف الناتجة
    st.write(f"Number of rows: {len(result_gdf)}")

    # إذا لم توجد نتائج
    if len(result_gdf) == 0:
        st.warning("No matching results were found.")
    else:
        # عرض أول 20 صفا من النتائج
        st.dataframe(result_gdf.head(20))

        # عرض النتيجة على الخريطة
        st.markdown('<div class="section-title">Result Map</div>', unsafe_allow_html=True)
        display_map(result_gdf, "result_map")

        # تحويل النتيجة إلى GeoJSON
        result_geojson = result_gdf.to_json()

        # زر التحميل
        st.download_button(
            label="Download Result as GeoJSON",
            data=result_geojson,
            file_name="join_result.geojson",
            mime="application/geo+json"
        )