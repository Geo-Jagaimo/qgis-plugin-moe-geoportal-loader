<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE TS>
<TS version="2.1">
<context>
    <name>MOELoaderAlgorithm</name>
    <message>
        <location filename="../data_loader/algorithm.py" line="102"/>
        <source>Dataset</source>
        <translation>データセット</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="127"/>
        <source>Prefectures</source>
        <translation>都道府県</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="155"/>
        <source>Extent to load</source>
        <translation>読み込む範囲</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="170"/>
        <source>Output coordinate system</source>
        <translation>出力レイヤのCRS</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="184"/>
        <source>Add as ArcGIS REST Server layer</source>
        <translation>ArcGIS REST Server layerとして追加</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="197"/>
        <source>Output layer</source>
        <translation>出力レイヤ</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="297"/>
        <source>Please select a prefecture.</source>
        <translation>都道府県を選択してください。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="252"/>
        <source>The extent must have a width and a height.</source>
        <translation>幅と高さのある範囲を指定してください。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="332"/>
        <source>Please specify the save location for the output layer.</source>
        <translation>出力レイヤの保存先を指定してください。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="602"/>
        <source>Failed to create output layer.</source>
        <translation>出力レイヤの作成に失敗しました。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="782"/>
        <source>Vegetation, mammal, bear, coral and seagrass maps of Japan, downloaded from &lt;a href=&quot;https://geoportal.env.go.jp/&quot;&gt;MOE GeoPortal&lt;/a&gt;, the geospatial information portal site of the Ministry of the Environment (CC BY 4.0).</source>
        <translation>植生図・哺乳類・クマ・サンゴ・藻場の地図データを、環境省の地理空間情報ポータルサイト「&lt;a href=&quot;https://geoportal.env.go.jp/&quot;&gt;環境ジオポータル&lt;/a&gt;」からダウンロードします（CC BY 4.0）。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="796"/>
        <source>The features are saved to the output with their style. If you specify an extent to load, such as a rectangle drawn on the map canvas or the extent of a layer, only the features intersecting it are downloaded. If necessary, the data can be added as an ArcGIS Feature Service layer instead.</source>
        <translation>地物はスタイルとともに出力先に保存されます。地図キャンバス上に描いた矩形やレイヤの範囲などで読み込む範囲を指定すると、その範囲に重なる地物だけをダウンロードします。必要に応じて、ダウンロードせずにArcGIS Feature Serviceレイヤとして追加することもできます。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="828"/>
        <source>Load MOE GeoPortal data (vegetation, mammals, corals, seagrass beds)</source>
        <translation>環境ジオポータルのデータを読み込む（植生図・哺乳類・サンゴ・藻場）</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="215"/>
        <source>Style file</source>
        <translation>スタイルファイル</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="803"/>
        <source>The style is also saved as a QML file and returned as STYLE. When you load OUTPUT yourself, as after processing.run(), apply it with layer.loadNamedStyle(STYLE).</source>
        <translation>スタイルはQMLファイルにも保存し、STYLEとして返します。processing.run()の後などでOUTPUTを自分で読み込むときは、layer.loadNamedStyle(STYLE)で適用してください。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="116"/>
        <source>Dataset ID</source>
        <translation>データセットID</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="116"/>
        <source>Selects the dataset by its ID instead of its position in Dataset. The IDs are: {ids}</source>
        <translation>データセットを、「データセット」の一覧の中の位置ではなくIDで選びます。IDは次のとおりです：{ids}</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="143"/>
        <source>Prefecture code (JIS)</source>
        <translation>都道府県コード（JIS）</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="143"/>
        <source>Selects the prefecture by its JIS code instead of its position in Prefectures: from 01 (Hokkaido) to 47 (Okinawa), and 13 for Tokyo.</source>
        <translation>都道府県を、「都道府県」の一覧の中の位置ではなくJISコードで選びます。01（北海道）から47（沖縄県）までで、東京都は13です。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="275"/>
        <source>Unknown dataset ID: {value}. The IDs are: {ids}</source>
        <translation>データセットのIDが正しくありません：{value}。IDは次のとおりです：{ids}</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="289"/>
        <source>Unknown prefecture code: {value}. The JIS codes are: {codes}</source>
        <translation>都道府県コードが正しくありません：{value}。JISコードは次のとおりです：{codes}</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="808"/>
        <source>From Python, select the dataset by its ID with DATASET and the prefecture by its JIS code with PREFECTURE_CODE, as {&quot;DATASET&quot;: &quot;vg_50000&quot;, &quot;PREFECTURE_CODE&quot;: &quot;13&quot;} for the 1/50,000 vegetation map of Tokyo: CATEGORY and PREFECTURE take positions in their lists.</source>
        <translation>Pythonからは、DATASETでデータセットをIDで、PREFECTURE_CODEで都道府県をJISコードで選べます。たとえば東京都の1/50,000現存植生図は{&quot;DATASET&quot;: &quot;vg_50000&quot;, &quot;PREFECTURE_CODE&quot;: &quot;13&quot;}です。CATEGORYとPREFECTUREは一覧の中の位置で指定します。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="102"/>
        <source>The position of the dataset in the list, from 0. New datasets are added at the end, so the positions do not change. To select the dataset by its ID, use DATASET.</source>
        <translation>一覧の中のデータセットの位置（0始まり）。新しいデータセットは末尾に追加するので、位置は変わりません。IDで選ぶときはDATASETを使います。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="127"/>
        <source>Required only for the datasets published per prefecture: {datasets}. The position of the prefecture in the list, from 0, not its JIS code: Tokyo is 12. To select the prefecture by its JIS code, use PREFECTURE_CODE.</source>
        <translation>都道府県別のデータセット（{datasets}）でだけ必須です。JISコードではなく一覧の中の位置（0始まり）で、東京都は12です。JISコードで選ぶときはPREFECTURE_CODEを使います。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="155"/>
        <source>Only the features intersecting the extent are downloaded. As a string, give xmin,xmax,ymin,ymax [CRS] in this order, such as {example}. Without a CRS, the coordinates are taken to be in the CRS of the project.</source>
        <translation>この範囲に重なる地物だけをダウンロードします。文字列ではxmin,xmax,ymin,ymax [CRS]の順に書きます（例：{example}）。CRSを省くと、座標はプロジェクトのCRSとみなされます。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="170"/>
        <source>Reprojects the features when saving them. When empty, they keep the CRS of the service. Not used for ArcGIS Feature Service layers.</source>
        <translation>保存するときに地物を投影変換します。空のときはサービスのCRSのままです。ArcGIS Feature Serviceレイヤとして追加するときは使いません。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="184"/>
        <source>Adds the data as an ArcGIS Feature Service layer instead of downloading the features. CRS is then not used.</source>
        <translation>地物をダウンロードせずに、ArcGIS Feature Serviceレイヤとして追加します。このときCRSは使いません。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="197"/>
        <source>Where to save the features. GeoPackage stores the style in the table, other formats in a QML file next to the output. Not needed when adding the data as an ArcGIS Feature Service layer.</source>
        <translation>地物の保存先。GeoPackageはテーブルの中に、その他の形式は出力の隣のQMLファイルにスタイルを保存します。ArcGIS Feature Serviceレイヤとして追加するときは不要です。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="216"/>
        <source>Number of features</source>
        <translation>地物数</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="219"/>
        <source>Source URL</source>
        <translation>取得元URL</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="222"/>
        <source>Credit line</source>
        <translation>出典表記</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="359"/>
        <source>Source: &quot;{title}&quot; ({credit}) ({url}), CC BY 4.0</source>
        <translation>出典：「{title}」({credit}) ({url}) CC BY 4.0</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="815"/>
        <source>FEATURE_COUNT is the number of features, SOURCE_URL the URL of the layer of the service and ATTRIBUTION the credit line to show with the data. If you edit or process the data, also state that and who did it, as the terms of use require.</source>
        <translation>FEATURE_COUNTは地物数、SOURCE_URLは取得元のサービスのレイヤのURL、ATTRIBUTIONはデータと一緒に示す出典表記です。データを編集・加工したときは、利用規約のとおり、そのことと編集・加工した者も記載してください。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="788"/>
        <source>Datasets: the 1/50,000 vegetation maps by prefecture, the 2024 vegetation maps by block, the vegetation overview map of the Northern Territories, the distribution maps of badgers, foxes and raccoon dogs, the national distribution meshes of bears and sika deer, the coral maps of the 4th and 5th surveys and the seagrass and seaweed bed maps of the 4th and 5th surveys.</source>
        <translation>データセット：都道府県別の1/50,000現存植生図、ブロック別の現存植生図2024、北方領土植生概況図、アナグマ・キツネ・タヌキの分布図、クマ類・ニホンジカの全国分布メッシュ、第4回・第5回調査のサンゴの分布図、第4回・第5回調査の藻場の分布図。</translation>
    </message>
</context>
</TS>
