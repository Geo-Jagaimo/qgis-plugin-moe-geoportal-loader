<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE TS>
<TS version="2.1">
<context>
    <name>MOELoaderAlgorithm</name>
    <message>
        <location filename="../data_loader/algorithm.py" line="77"/>
        <source>Dataset</source>
        <translation>データセット</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="87"/>
        <source>Prefectures</source>
        <translation>都道府県</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="97"/>
        <source>Extent to load</source>
        <translation>読み込む範囲</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="106"/>
        <source>Output coordinate system</source>
        <translation>出力レイヤのCRS</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="115"/>
        <source>Add as ArcGIS REST Server layer</source>
        <translation>ArcGIS REST Server layerとして追加</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="124"/>
        <source>Output layer</source>
        <translation>出力レイヤ</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="143"/>
        <source>Please select a prefecture.</source>
        <translation>都道府県を選択してください。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="149"/>
        <source>The extent must have a width and a height.</source>
        <translation>幅と高さのある範囲を指定してください。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="195"/>
        <source>Please specify the save location for the output layer.</source>
        <translation>出力レイヤの保存先を指定してください。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="443"/>
        <source>Failed to create output layer.</source>
        <translation>出力レイヤの作成に失敗しました。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="618"/>
        <source>Vegetation, mammal, bear, coral and seagrass maps of Japan, downloaded from &lt;a href=&quot;https://geoportal.env.go.jp/&quot;&gt;MOE GeoPortal&lt;/a&gt;, the geospatial information portal site of the Ministry of the Environment (CC BY 4.0).</source>
        <translation>植生図・哺乳類・クマ・サンゴ・藻場の地図データを、環境省の地理空間情報ポータルサイト「&lt;a href=&quot;https://geoportal.env.go.jp/&quot;&gt;環境ジオポータル&lt;/a&gt;」からダウンロードします（CC BY 4.0）。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="624"/>
        <source>Datasets: the 1/50,000 vegetation maps by prefecture, the 2024 vegetation maps by block, the vegetation overview map of the Northern Territories, the distribution maps of badgers, foxes and raccoon dogs, the national distribution meshes of bears, the coral maps of the 4th and 5th surveys and the seagrass and seaweed bed maps of the 4th and 5th surveys.</source>
        <translation>データセット：都道府県別の1/50,000現存植生図、ブロック別の現存植生図2024、北方領土植生概況図、アナグマ・キツネ・タヌキの分布図、クマ類の全国分布メッシュ、第4回・第5回調査のサンゴの分布図、第4回・第5回調査の藻場の分布図。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="632"/>
        <source>The features are saved to the output with their style. If you specify an extent to load, such as a rectangle drawn on the map canvas or the extent of a layer, only the features intersecting it are downloaded. If necessary, the data can be added as an ArcGIS Feature Service layer instead.</source>
        <translation>地物はスタイルとともに出力先に保存されます。地図キャンバス上に描いた矩形やレイヤの範囲などで読み込む範囲を指定すると、その範囲に重なる地物だけをダウンロードします。必要に応じて、ダウンロードせずにArcGIS Feature Serviceレイヤとして追加することもできます。</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="651"/>
        <source>Load MOE GeoPortal data (vegetation, mammals, corals, seagrass beds)</source>
        <translation>環境ジオポータルのデータを読み込む（植生図・哺乳類・サンゴ・藻場）</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="134"/>
        <source>Style file</source>
        <translation>スタイルファイル</translation>
    </message>
    <message>
        <location filename="../data_loader/algorithm.py" line="639"/>
        <source>The style is also saved as a QML file and returned as STYLE. When you load OUTPUT yourself, as after processing.run(), apply it with layer.loadNamedStyle(STYLE).</source>
        <translation>スタイルはQMLファイルにも保存し、STYLEとして返します。processing.run()の後などでOUTPUTを自分で読み込むときは、layer.loadNamedStyle(STYLE)で適用してください。</translation>
    </message>
</context>
</TS>
